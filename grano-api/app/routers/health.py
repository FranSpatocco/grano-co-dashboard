from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.database import get_db

router = APIRouter(tags=["Sistema"])


@router.get("/health", summary="Estado del servicio y de la base de datos")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(503, "Base de datos no disponible")
    return {"status": "ok", "version": __version__}
