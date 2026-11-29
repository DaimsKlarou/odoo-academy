import os

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db

router = APIRouter(tags=["supervision"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> JSONResponse:
    """Sonde de santé : n'expose ni configuration ni détail d'erreur."""
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "indisponible"
    status_code = 200 if database == "ok" else 503
    return JSONResponse(
        {
            "status": "ok" if database == "ok" else "degrade",
            "service": "api",
            "database": database,
            "version": os.environ.get("GIT_SHA", "local")[:7],
        },
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )
