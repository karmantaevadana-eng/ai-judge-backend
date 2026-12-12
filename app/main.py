"""AI Judge backend entry point.  Run:  uvicorn app.main:app --reload --port 8000"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import router
from .config import CORS_ORIGINS
from .db import Base, SessionLocal, engine
from .seed import seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(title="AI Judge API", version="1.0.0", lifespan=lifespan,
              description="Legal assistance and decision-support system (Kazakhstan law). Not legal advice.")

app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok"}
