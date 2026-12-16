from math import ceil
from typing import Any

from fastapi import HTTPException, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


class PageParams:
    def __init__(
        self,
        page: int = Query(1, ge=1, description="Número de página (desde 1)"),
        size: int = Query(20, ge=1, le=100, description="Elementos por página (máx. 100)"),
    ):
        self.page, self.size = page, size


def parse_order(orden: str, allowed: dict[str, Any], default: str) -> list:
    """`orden=precio` asc, `orden=-precio` desc. Siempre desempata por id (paginación estable)."""
    desc = orden.startswith("-")
    key = orden.lstrip("-+")
    if key not in allowed:
        raise HTTPException(422, f"orden inválido; opciones: {', '.join(allowed)} (prefijo '-' = descendente)")
    col = allowed[key]
    return [col.desc() if desc else col.asc(), allowed[default].asc()]


def paginate(db: Session, stmt: Select, params: PageParams, order_by: list) -> dict:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.scalars(stmt.order_by(*order_by).limit(params.size).offset((params.page - 1) * params.size)).unique().all()
    return {"items": rows, "total": total, "page": params.page, "size": params.size, "pages": ceil(total / params.size)}
