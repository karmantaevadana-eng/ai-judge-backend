"""REST API. Paths match the contract expected by the React frontend (see frontend README)."""
import copy
import secrets
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .config import ALLOWED_EXT, MAX_FILE_MB
from .db import AuditRow, RequestRow, UserRow, get_db, log_audit, now_iso
from .security import create_token, current_user, hash_password, require_role, verify_password
from .services import generator, retrieval
from .services.pipeline import pick_specialist, process_request

router = APIRouter()


# ------------------------------------------------------------------ helpers
def can_see(user: UserRow, row: RequestRow) -> bool:
    if user.role == "citizen":
        return row.owner_id == user.id
    if user.role == "specialist":
        return row.assigned_to == user.id
    return False  # administrators never read case content


def get_visible(db: Session, user: UserRow, req_id: str, action: str = "OPEN_CASE") -> RequestRow:
    row = db.get(RequestRow, req_id)
    if row is None or not can_see(user, row):
        log_audit(db, user.email, action, req_id, "denied")
        raise HTTPException(403, "403 Forbidden: insufficient role or not assigned")
    return row


def save(db: Session, row: RequestRow, data: dict):
    row.data = data
    row.assigned_to = data.get("assignedTo")
    db.commit()


def next_id(db: Session) -> str:
    nums = [int(r[0].split("-")[1]) for r in db.query(RequestRow.id).all() if r[0].startswith("REQ-")]
    return f"REQ-{max(nums, default=1043) + 1}"


# ------------------------------------------------------------------ auth
class LoginBody(BaseModel):
    email: str
    password: str


@router.post("/auth/login")
def login(body: LoginBody, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.query(UserRow).filter(UserRow.email == email).first()
    if user is None or not verify_password(body.password, user.password_hash):
        log_audit(db, email, "LOGIN", "session", "denied")
        raise HTTPException(401, "Invalid email or password")
    log_audit(db, user.email, "LOGIN", "session")
    return {"access_token": create_token(user.id), "token_type": "bearer", "user": user.public()}


@router.get("/auth/me")
def me(user: UserRow = Depends(current_user)):
    return user.public()


# ------------------------------------------------------------------ requests
@router.get("/requests")
def list_requests(user: UserRow = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(RequestRow)
    if user.role == "citizen":
        q = q.filter(RequestRow.owner_id == user.id)
    elif user.role == "specialist":
        q = q.filter(RequestRow.assigned_to == user.id)
    else:
        return []
    return [r.data for r in q.order_by(RequestRow.created_at.desc()).all()]


@router.post("/requests")
async def create_request(
    background: BackgroundTasks,
    title: str = Form(""),
    question: str = Form(...),
    language: Literal["en", "ru", "kk"] = Form("en"),
    files: list[UploadFile] = File(default=[]),
    user: UserRow = Depends(require_role("citizen")),
    db: Session = Depends(get_db),
):
    if not question.strip():
        raise HTTPException(400, "Question must not be empty")
    uploads: list[tuple[str, str, bytes]] = []
    for f in files:
        name = f.filename or "file"
        ext = name[name.rfind("."):].lower() if "." in name else ""
        content = await f.read()
        if ext not in ALLOWED_EXT:
            raise HTTPException(400, f"File type not allowed: {name}")
        if len(content) > MAX_FILE_MB * 1024 * 1024:
            raise HTTPException(400, f"File too large (max {MAX_FILE_MB} MB): {name}")
        uploads.append((name, f.content_type or "", content))

    req_id = next_id(db)
    created = now_iso()
    data = {
        "id": req_id, "ownerId": user.id, "ownerName": user.full_name,
        "title": title.strip() or question.strip()[:48] + "…", "question": question.strip(),
        "language": language, "area": "unknown", "status": "received", "createdAt": created,
        "documents": [], "chat": [],
    }
    db.add(RequestRow(id=req_id, owner_id=user.id, assigned_to=None, created_at=created, data=data))
    db.commit()
    log_audit(db, user.email, "REQUEST_CREATE", req_id)
    background.add_task(process_request, req_id, uploads)
    return {"id": req_id}


@router.get("/requests/{req_id}")
def get_request(req_id: str, user: UserRow = Depends(current_user), db: Session = Depends(get_db)):
    return get_visible(db, user, req_id).data


class MessageBody(BaseModel):
    text: str


@router.post("/requests/{req_id}/messages")
def send_message(req_id: str, body: MessageBody, user: UserRow = Depends(current_user), db: Session = Depends(get_db)):
    row = get_visible(db, user, req_id, "SEND_MESSAGE")
    data = copy.deepcopy(row.data)
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "Message must not be empty")
    data["chat"].append({"id": f"m{secrets.token_hex(4)}", "author": "user", "text": text, "at": now_iso()})
    answer = generator.follow_up_answer(text, data.get("result"), data["language"])
    data["chat"].append({"id": f"m{secrets.token_hex(4)}", "author": "assistant", "text": answer, "at": now_iso()})
    save(db, row, data)
    return data


@router.post("/requests/{req_id}/review-request")
def request_review(req_id: str, user: UserRow = Depends(require_role("citizen")), db: Session = Depends(get_db)):
    row = db.get(RequestRow, req_id)
    if row is None or row.owner_id != user.id:
        log_audit(db, user.email, "REVIEW_REQUEST", req_id, "denied")
        raise HTTPException(403, "403 Forbidden: insufficient role or not assigned")
    data = copy.deepcopy(row.data)
    data.update(assignedTo=pick_specialist(db), reviewState="pending", status="needs_review")
    save(db, row, data)
    log_audit(db, user.email, "REVIEW_REQUEST", req_id)
    return data


# ------------------------------------------------------------------ specialist review
class ReviewPatch(BaseModel):
    notes: str | None = None
    verified: list[str] | None = None  # chunk ids confirmed by the specialist
    state: Literal["pending", "in_review", "approved", "returned"] | None = None


@router.patch("/cases/{req_id}/review")
def save_review(req_id: str, patch: ReviewPatch, user: UserRow = Depends(require_role("specialist")),
                db: Session = Depends(get_db)):
    row = db.get(RequestRow, req_id)
    if row is None or row.assigned_to != user.id:
        log_audit(db, user.email, "REVIEW_SAVE", req_id, "denied")
        raise HTTPException(403, "403 Forbidden: insufficient role or not assigned")
    data = copy.deepcopy(row.data)
    if patch.notes is not None:
        data["specialistNotes"] = patch.notes
    if patch.verified is not None and data.get("result"):
        for c in data["result"]["citations"]:
            c["verified"] = c["chunk"]["id"] in patch.verified
    if patch.state:
        data["reviewState"] = patch.state
        if patch.state == "approved":
            data["status"] = "ready"
        log_audit(db, user.email, "REVIEW_APPROVE" if patch.state == "approved" else "REVIEW_RETURN", req_id)
    else:
        data["reviewState"] = "in_review"
        log_audit(db, user.email, "REVIEW_SAVE", req_id)
    save(db, row, data)
    return data


# ------------------------------------------------------------------ legal search
@router.get("/legal/search")
def legal_search(q: str, area: Literal["labor", "civil", "consumer", "personal_data"] | None = None,
                 user: UserRow = Depends(current_user)):
    return retrieval.hybrid_search(q, top_k=8, area=area)


# ------------------------------------------------------------------ admin
@router.get("/admin/users")
def admin_users(user: UserRow = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return [u.public() for u in db.query(UserRow).order_by(UserRow.id).all()]


class RoleBody(BaseModel):
    role: Literal["citizen", "specialist", "admin"]


@router.put("/admin/users/{target_id}/role")
def admin_set_role(target_id: str, body: RoleBody, user: UserRow = Depends(require_role("admin")),
                   db: Session = Depends(get_db)):
    target = db.get(UserRow, target_id)
    if target is None:
        raise HTTPException(404, "User not found")
    target.role = body.role
    db.commit()
    log_audit(db, user.email, "ROLE_CHANGE", f"{target_id} → {body.role}")
    return [u.public() for u in db.query(UserRow).order_by(UserRow.id).all()]


@router.get("/admin/audit")
def admin_audit(user: UserRow = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.query(AuditRow).order_by(AuditRow.at.desc(), AuditRow.id.desc()).limit(500).all()
    return [r.public() for r in rows]


# ------------------------------------------------------------------ registration
class RegisterBody(BaseModel):
    fullName: str
    email: str
    password: str


@router.post("/auth/register")
def register(body: RegisterBody, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if "@" not in email or len(body.password) < 4:
        raise HTTPException(400, "Invalid email or password too short")
    if db.query(UserRow).filter(UserRow.email == email).first():
        raise HTTPException(409, "Email already registered")
    ids = [int(u[0][1:]) for u in db.query(UserRow.id).all() if u[0][1:].isdigit()]
    user = UserRow(id=f"u{max(ids, default=0) + 1}", full_name=body.fullName.strip(), email=email,
                   role="citizen", password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    log_audit(db, email, "REGISTER", user.id)
    return {"access_token": create_token(user.id), "token_type": "bearer", "user": user.public()}
