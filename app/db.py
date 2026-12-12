"""Database: SQLAlchemy models.

A legal request is stored as one JSON document (column `data`) whose shape is
exactly the `LegalRequest` type of the React frontend (camelCase). This keeps
the API and the UI in sync without a second mapping layer.
"""
from datetime import datetime, timezone

from sqlalchemy import JSON, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import DATABASE_URL

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    full_name: Mapped[str] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    role: Mapped[str] = mapped_column(String)  # citizen | specialist | admin
    password_hash: Mapped[str] = mapped_column(String)

    def public(self) -> dict:
        return {"id": self.id, "fullName": self.full_name, "email": self.email, "role": self.role}


class RequestRow(Base):
    __tablename__ = "requests"
    id: Mapped[str] = mapped_column(String, primary_key=True)  # REQ-1044 ...
    owner_id: Mapped[str] = mapped_column(String, index=True)
    assigned_to: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    created_at: Mapped[str] = mapped_column(String)
    data: Mapped[dict] = mapped_column(JSON)  # the full LegalRequest document


class AuditRow(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[str] = mapped_column(String, index=True)
    actor: Mapped[str] = mapped_column(String)
    action: Mapped[str] = mapped_column(String)
    target: Mapped[str] = mapped_column(String)
    outcome: Mapped[str] = mapped_column(String)  # success | denied | warning

    def public(self) -> dict:
        return {
            "id": f"a{self.id}", "at": self.at, "actor": self.actor,
            "action": self.action, "target": self.target, "outcome": self.outcome,
        }


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def log_audit(db, actor: str, action: str, target: str, outcome: str = "success", at: str | None = None):
    db.add(AuditRow(at=at or now_iso(), actor=actor, action=action, target=target, outcome=outcome))
    db.commit()
