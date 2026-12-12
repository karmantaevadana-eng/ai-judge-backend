"""Demo data (same people and cases as the frontend demo mode). Runs only on an empty database."""
from .db import AuditRow, RequestRow, UserRow
from .security import hash_password
from .services import generator, retrieval

USERS = [
    ("u1", "Aigerim Sadykova", "citizen@aijudge.kz", "citizen"),
    ("u2", "Nurlan Abenov (Advocate)", "lawyer@aijudge.kz", "specialist"),
    ("u3", "System Administrator", "admin@aijudge.kz", "admin"),
    ("u4", "Daniyar Omarov", "daniyar@mail.kz", "citizen"),
]
DEMO_PASSWORD = "demo"

Q1 = "I was fired from my job last week without any explanation and they still have not paid my salary for October and compensation for unused vacation."
Q2 = "I bought a phone two weeks ago and it is broken, the screen does not work. The shop refuses to give a refund and says only repair is possible."
Q3 = "Can my neighbour's dog be considered dangerous under international maritime law?"


def _result(q: str):
    out = retrieval.hybrid_search(q)
    return out, generator.compose_answer(out, "en")


def seed(db):
    if db.query(UserRow).count() > 0:
        return
    pw = hash_password(DEMO_PASSWORD)
    for uid, name, email, role in USERS:
        db.add(UserRow(id=uid, full_name=name, email=email, role=role, password_hash=pw))

    def req(id, owner, owner_name, title, q, area, status, created, docs, result, assigned=None, state=None, notes=None):
        data = {
            "id": id, "ownerId": owner, "ownerName": owner_name, "title": title, "question": q,
            "language": "en", "area": area, "status": status, "createdAt": created,
            "documents": docs, "result": result, "chat": [],
        }
        if assigned:
            data["assignedTo"] = assigned
        if state:
            data["reviewState"] = state
        if notes:
            data["specialistNotes"] = notes
        db.add(RequestRow(id=id, owner_id=owner, assigned_to=assigned, created_at=created, data=data))

    o3, r3 = _result(Q3)
    o1, r1 = _result(Q1)
    o2, r2 = _result(Q2)
    req("REQ-1041", "u1", "Aigerim Sadykova", "Neighbour's dog and maritime law", Q3, o3["area"], "ready",
        "2026-12-07T08:30:00Z", [], r3)
    req("REQ-1042", "u4", "Daniyar Omarov", "Dismissal without explanation, unpaid salary", Q1, o1["area"],
        "needs_review", "2026-12-08T10:14:00Z", [{
            "id": "d1", "fileName": "employment_contract_scan.jpg", "fileType": "image/jpeg", "sizeKb": 842,
            "method": "ocr", "ocrConfidence": 0.71, "pages": 1,
            "extractedText": 'EMPLOYMENT CONTRACT No. 17/2025\nAlmaty, 01.03.2025\nEmployer: LLP "S*** Trade"\nEmployee: D. O*****\nPosition: sales manager\nSalary: 350 000 KZT per month, paid not later than the 10th day of the following month.\nAnnual paid leave: 24 calendar days.\n[low-confidence region: signature block]',
        }], r1, "u2", "pending")
    req("REQ-1043", "u1", "Aigerim Sadykova", "Defective phone, shop refuses refund", Q2, o2["area"], "ready",
        "2026-12-09T15:40:00Z", [{
            "id": "d2", "fileName": "receipt.pdf", "fileType": "application/pdf", "sizeKb": 96, "method": "native",
            "ocrConfidence": 1, "pages": 1,
            "extractedText": "Fiscal receipt No. 000123\nSmartphone X12 128GB — 189 990 KZT\nDate: 25.11.2026\nWarranty: 12 months",
        }], r2, "u2", "approved",
        "Art. 30 applies; the consumer chooses the remedy, not the seller. Recommended to submit a written claim.")

    for at, actor, action, target, outcome in [
        ("2026-12-08T10:14:03Z", "daniyar@mail.kz", "REQUEST_CREATE", "REQ-1042", "success"),
        ("2026-12-08T10:14:09Z", "system", "OCR_LOW_CONFIDENCE", "employment_contract_scan.jpg", "warning"),
        ("2026-12-09T09:01:44Z", "lawyer@aijudge.kz", "LOGIN", "session", "success"),
        ("2026-12-09T09:05:12Z", "citizen@aijudge.kz", "OPEN_CASE", "REQ-1042", "denied"),
        ("2026-12-09T15:40:20Z", "citizen@aijudge.kz", "REQUEST_CREATE", "REQ-1043", "success"),
        ("2026-12-10T11:22:31Z", "lawyer@aijudge.kz", "REVIEW_APPROVE", "REQ-1043", "success"),
    ]:
        db.add(AuditRow(at=at, actor=actor, action=action, target=target, outcome=outcome))
    db.commit()
