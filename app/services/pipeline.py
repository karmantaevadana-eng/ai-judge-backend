"""Request pipeline: received -> extracting -> retrieving -> generating -> ready / needs_review.

Runs in a background task so the frontend can poll GET /requests/{id} and show
the progress steps.
"""
import copy

from ..db import RequestRow, SessionLocal, log_audit, now_iso
from . import documents, generator, retrieval


def _set(db, row: RequestRow, **changes):
    data = copy.deepcopy(row.data)
    data.update(changes)
    row.data = data
    if "assignedTo" in changes:
        row.assigned_to = changes["assignedTo"]
    db.commit()


def pick_specialist(db) -> str | None:
    from ..db import UserRow

    s = db.query(UserRow).filter(UserRow.role == "specialist").order_by(UserRow.id).first()
    return s.id if s else None


def process_request(req_id: str, files: list[tuple[str, str, bytes]]):
    db = SessionLocal()
    try:
        row = db.get(RequestRow, req_id)
        data = row.data
        docs = []
        if files:
            _set(db, row, status="extracting")
            docs = [documents.extract(name, ftype, content) for name, ftype, content in files]
            _set(db, row, documents=docs)
            for d in docs:
                if d["method"] == "ocr" and d["ocrConfidence"] < documents.LOW_OCR:
                    log_audit(db, "system", "OCR_LOW_CONFIDENCE", d["fileName"], "warning")

        _set(db, row, status="retrieving")
        extra = " ".join(d["extractedText"] for d in docs if not d["extractedText"].startswith("["))
        outcome = retrieval.hybrid_search(f'{data["title"]} {data["question"]} {extra}')

        _set(db, row, status="generating")
        result = generator.compose_answer(outcome, data["language"])
        low_ocr = any(d["method"] == "ocr" and d["ocrConfidence"] < documents.LOW_OCR for d in docs)

        changes = {"area": outcome["area"], "result": result, "status": "needs_review" if low_ocr else "ready"}
        if low_ocr:
            specialist = pick_specialist(db)
            changes.update(assignedTo=specialist, reviewState="pending")
        _set(db, row, **changes)
        if result["insufficientContext"]:
            log_audit(db, "system", "ABSTAIN_INSUFFICIENT_CONTEXT", req_id, "warning")
    except Exception as e:  # never leave a request stuck in "generating"
        db.rollback()
        row = db.get(RequestRow, req_id)
        if row:
            _set(db, row, status="needs_review", specialistNotes=f"Automatic processing failed: {e}")
        log_audit(db, "system", "PIPELINE_ERROR", req_id, "warning")
    finally:
        db.close()
