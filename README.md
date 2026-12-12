# AI Judge — Backend (FastAPI)

Backend of the diploma project "AI Judge — intelligent legal assistance system" (Kazakhstan law).
It implements exactly the REST contract the React frontend expects (`frontend/src/services/api.ts`).

## Quick start (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- API docs (Swagger): http://localhost:8000/docs
- Health check: http://localhost:8000/api/health
- On the first start the database `aijudge.db` (SQLite) is created and filled with demo data.

Run the tests: `python -m pytest -q`

## Connect the frontend

In `frontend/.env` put:

```
VITE_API_URL=http://localhost:8000/api
```

then `npm run dev`. Without this line the frontend works in demo mode (no backend).

Demo accounts (password `demo`): `citizen@aijudge.kz`, `lawyer@aijudge.kz`, `admin@aijudge.kz`.

## Endpoints

| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | /api/auth/login | all | `{access_token, user}` |
| POST | /api/auth/register | all | new citizen account |
| GET | /api/requests | citizen / specialist | own / assigned requests (admin gets `[]`) |
| POST | /api/requests | citizen | multipart: title, question, language, files[] → `{id}`; processing runs in background |
| GET | /api/requests/{id} | owner / assigned | request with `status`, documents, result (frontend polls this) |
| POST | /api/requests/{id}/messages | owner / assigned | follow-up question |
| POST | /api/requests/{id}/review-request | owner | send to a specialist |
| PATCH | /api/cases/{id}/review | assigned specialist | notes, verified citations, decision |
| GET | /api/legal/search?q=&area= | all | hybrid search |
| GET | /api/admin/users, PUT /api/admin/users/{id}/role | admin | RBAC |
| GET | /api/admin/audit | admin | audit log |

Request status flow: `received → extracting → retrieving → generating → ready | needs_review`.

## How it is built

```
app/
  main.py            app start, CORS, creates tables + demo data
  api.py             all routes + access rules (RBAC)
  db.py              SQLAlchemy models: users, requests (JSON document), audit
  security.py        password hashing, JWT, role checks
  corpus.py          demo legal articles (paraphrased; replace with Adilet data)
  seed.py            demo users and cases
  services/
    retrieval.py     BM25 + semantic + Reciprocal Rank Fusion (0.3 / 0.7), abstention
    generator.py     citation-grounded answer (templates, EN/RU/KK) + follow-up answers
    documents.py     text extraction: txt, pdf, docx, OCR for images
    pipeline.py      background processing of a request
tests/               pytest tests for auth, RBAC, search, flow, review, admin
```

## What works now / what is next for the backend

Works: login/JWT/RBAC, request pipeline with status polling, hybrid search with abstention
("insufficient context"), file validation, PDF/DOCX/TXT extraction, specialist review, audit log, tests.

Optional features that need extra installs (code is ready, they switch on automatically):

1. **Real semantic search** (multilingual-e5-small, 384 dims):
   `pip install sentence-transformers`, then set `USE_EMBEDDINGS=1`.
2. **OCR for images**: install the Tesseract program (with rus + kaz language data), then `pip install pytesseract`.
   Without it, image uploads get confidence 0 and are routed to a specialist.
3. **PostgreSQL**: `pip install psycopg2-binary` and set
   `DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/aijudge`.

TODO (good tasks for the backend author):

- Replace the demo corpus in `corpus.py` with real articles loaded from Adilet; store vectors in PostgreSQL + pgvector.
- Replace the template generator in `generator.py` with an LLM call (keep the output shape; answer only from retrieved context).
- OCR for scanned PDFs (needs `pdf2image` + Poppler).
- Store original uploaded files (now only the extracted text is kept).
- Alembic migrations, stronger passwords policy, rate limiting.
- Set a strong `SECRET_KEY` environment variable in production.

> The system gives legal information, not legal advice.
