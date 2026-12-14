"""FastAPI app entry point.

Run from the backend/ folder:
    python -m uvicorn app.main:app --reload

Online, this one app also serves the website: the files that "npm run build" creates.
During development, Vite serves the website instead (see frontend/vite.config.ts).
"""

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import config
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


def add_website(app: FastAPI, folder: Path) -> None:
    """Serve the built website. Must come last, because it answers every remaining address."""
    app.mount("/assets", StaticFiles(directory=folder / "assets"))

    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
        # Pages like /chat exist only in React, so they all get the same HTML file.
        # "no-cache" makes browsers check for a new version after each deployment.
        return FileResponse(folder / "index.html", headers={"Cache-Control": "no-cache"})


if config.WEBSITE_DIR.exists():
    add_website(app, config.WEBSITE_DIR)
