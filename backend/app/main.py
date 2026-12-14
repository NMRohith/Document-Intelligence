"""FastAPI app entry point.

Run from the backend/ folder:
    python -m uvicorn app.main:app --reload
"""

import logging

from fastapi import FastAPI

from app.routers import chat, documents, users

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
)

app = FastAPI(title="Document Intelligence")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(users.router)
