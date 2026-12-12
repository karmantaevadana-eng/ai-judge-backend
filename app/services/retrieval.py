"""Hybrid retrieval: BM25 (lexical) + semantic similarity, fused with RRF.

Output shape = `RetrievalOutcome` of the frontend:
  {citations: [{chunk, score, lexicalRank, semanticRank}], area, insufficient, topScore}

Semantic part:
  * default      -> concept/keyword matching (EN/RU/KK), works with no downloads
  * USE_EMBEDDINGS=1 + `pip install sentence-transformers` -> real multilingual
    embeddings (intfloat/multilingual-e5-small, 384 dims). The better of the two
    signals is used, so Russian/Kazakh questions work against the English corpus.
"""
import math
import re

from ..config import ABSTAIN_THRESHOLD, EMBEDDING_MODEL, USE_EMBEDDINGS, W_LEXICAL, W_SEMANTIC
from ..corpus import CORPUS

RRF_K = 60

STOP = set(
    (
        "the and for are but not you your was were they them their this that with without from have has had any can could "
        "would should will what when where which who how about after before into than then there here also only such other "
        "week weeks last still does did says said under law laws "
        "что как это для его она они мне меня уже был была было при или так тоже если когда чтобы "
        "және бұл мен сен бар жоқ үшін деп"
    ).split()
)


def tokenize(s: str) -> list[str]:
    words = re.findall(r"[^\W_]+", s.lower())
    return [w for w in words if len(w) > 2 and w not in STOP]


def stem(w: str) -> str:
    """Crude multilingual stemming so 'зарплату' matches 'зарплата'."""
    return w[: max(4, len(w) - 2)] if len(w) > 5 else w


# ---------- lexical (BM25) ----------
_DOC_TOKENS = {c["id"]: tokenize(f'{c["heading"]} {c["text"]}') for c in CORPUS}


def lexical_score(query_tokens: list[str], chunk: dict) -> float:
    doc = _DOC_TOKENS[chunk["id"]]
    tf: dict[str, int] = {}
    for t in doc:
        tf[t] = tf.get(t, 0) + 1
    k1, b, avg_len = 1.2, 0.75, 60
    n = len(CORPUS)
    score = 0.0
    for q in set(query_tokens):
        f = tf.get(q, 0)
        if not f:
            continue
        df = sum(1 for toks in _DOC_TOKENS.values() if q in toks)
        idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
        score += idf * ((f * (k1 + 1)) / (f + k1 * (1 - b + (b * len(doc)) / avg_len)))
    return score


# ---------- semantic ----------
def keyword_semantic_score(raw_query: str, chunk: dict) -> float:
    q = raw_query.lower()
    q_stems = [stem(t) for t in tokenize(raw_query)]
    hits = 0
    for raw in chunk["keywords"]:
        kw = raw.lower()
        if " " in kw:
            if kw in q:
                hits += 1
        else:
            ks = stem(kw)
            if any(s == ks or (len(s) >= 4 and ks.startswith(s)) for s in q_stems):
                hits += 1
    return min(1.0, hits / 2.5)


_embedder = None
_chunk_vecs = None


def _load_embeddings():
    """Load the embedding model once. Returns False if unavailable."""
    global _embedder, _chunk_vecs
    if _embedder is not None:
        return True
    if not USE_EMBEDDINGS:
        return False
    try:
        from sentence_transformers import SentenceTransformer

        _embedder = SentenceTransformer(EMBEDDING_MODEL)
        texts = [f'passage: {c["heading"]}. {c["text"]}' for c in CORPUS]
        _chunk_vecs = _embedder.encode(texts, normalize_embeddings=True)
        return True
    except Exception as e:  # missing package / no internet to download the model
        print(f"[retrieval] embeddings unavailable ({e}); using keyword semantic scoring")
        return False


def semantic_scores(query: str, pool: list[dict]) -> list[float]:
    base = [keyword_semantic_score(query, c) for c in pool]
    if not _load_embeddings():
        return base
    qv = _embedder.encode([f"query: {query}"], normalize_embeddings=True)[0]
    index = {c["id"]: i for i, c in enumerate(CORPUS)}
    out = []
    for c, kw in zip(pool, base):
        cos = float(qv @ _chunk_vecs[index[c["id"]]])
        # e5 cosines for unrelated text sit around 0.75-0.8; rescale to 0..1
        scaled = max(0.0, min(1.0, (cos - 0.8) / 0.15))
        out.append(max(kw, scaled))
    return out


def _rank(scores: list[float]) -> list[float]:
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    ranks = [math.inf] * len(scores)
    for pos, idx in enumerate(order):
        if scores[idx] > 0:
            ranks[idx] = pos + 1
    return ranks


def hybrid_search(query: str, top_k: int = 4, area: str | None = None) -> dict:
    pool = [c for c in CORPUS if c["area"] == area] if area else CORPUS
    q_tokens = tokenize(query)
    lex = [lexical_score(q_tokens, c) for c in pool]
    sem = semantic_scores(query, pool)
    lex_rank, sem_rank = _rank(lex), _rank(sem)

    fused = []
    for i, chunk in enumerate(pool):
        rrf = 0.0
        if math.isfinite(lex_rank[i]):
            rrf += W_LEXICAL / (RRF_K + lex_rank[i])
        if math.isfinite(sem_rank[i]):
            rrf += W_SEMANTIC / (RRF_K + sem_rank[i])
        evidence = min(1.0, sem[i] * 0.85 + min(lex[i], 6) / 15)
        fused.append({
            "chunk": chunk,
            "rrf": rrf,
            "score": round(evidence, 2),
            "lexicalRank": int(lex_rank[i]) if math.isfinite(lex_rank[i]) else 0,
            "semanticRank": int(sem_rank[i]) if math.isfinite(sem_rank[i]) else 0,
        })

    top = sorted((f for f in fused if f["rrf"] > 0), key=lambda f: f["score"] + f["rrf"] * 20, reverse=True)[:top_k]
    top_score = top[0]["score"] if top else 0.0
    citations = [
        {"chunk": f["chunk"], "score": f["score"], "lexicalRank": f["lexicalRank"], "semanticRank": f["semanticRank"]}
        for f in top
        if f["score"] >= ABSTAIN_THRESHOLD / 2
    ]
    return {
        "citations": citations,
        "area": top[0]["chunk"]["area"] if top and top_score >= ABSTAIN_THRESHOLD else "unknown",
        "insufficient": top_score < ABSTAIN_THRESHOLD or not citations,
        "topScore": top_score,
    }
