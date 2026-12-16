from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.deps import usuario_actual
from app.models import OrdenDB, OrdenItemDB, ProductoDB
from app.schemas import ProductoTop, ResumenVentas, VentaCategoria, VentaDia, VentaHora

router = APIRouter(prefix="/estadisticas", tags=["Estadísticas"], dependencies=[Depends(usuario_actual)])

COMPLETADA = OrdenDB.estado == "completada"


class Rango:
    """Rango [desde, hasta] inclusive. Por defecto, los últimos 30 días."""

    def __init__(
        self,
        desde: date | None = Query(None, description="Por defecto, hace 30 días"),
        hasta: date | None = Query(None, description="Por defecto, hoy"),
        settings: Settings = Depends(get_settings),
    ):
        hoy = datetime.now(ZoneInfo(settings.timezone)).date()
        self.hasta = hasta or hoy
        self.desde = desde or (self.hasta - timedelta(days=29))
        if self.desde > self.hasta:
            raise HTTPException(422, "desde no puede ser posterior a hasta")
        if (self.hasta - self.desde).days > 366:
            raise HTTPException(422, "El rango máximo es de 366 días")
        self.ini = datetime.combine(self.desde, time.min)
        self.fin = datetime.combine(self.hasta + timedelta(days=1), time.min)

    def filtro(self):
        return (OrdenDB.fecha >= self.ini, OrdenDB.fecha < self.fin, COMPLETADA)


@router.get("/resumen", response_model=ResumenVentas, summary="KPIs del período")
def resumen(r: Rango = Depends(), db: Session = Depends(get_db)):
    ventas, ordenes = db.execute(
        select(func.coalesce(func.sum(OrdenDB.total), 0), func.count(OrdenDB.id)).where(*r.filtro())
    ).one()
    unidades = db.scalar(
        select(func.coalesce(func.sum(OrdenItemDB.cantidad), 0)).join(OrdenDB).where(*r.filtro())
    )
    return ResumenVentas(
        desde=r.desde, hasta=r.hasta, ventas=ventas, ordenes=ordenes,
        ticket_promedio=round(ventas / ordenes) if ordenes else 0, unidades=unidades,
    )


@router.get("/ventas-diarias", response_model=list[VentaDia], summary="Ventas por día")
def ventas_diarias(r: Rango = Depends(), db: Session = Depends(get_db)):
    dia = func.date(OrdenDB.fecha)
    filas = db.execute(
        select(dia, func.sum(OrdenDB.total), func.count(OrdenDB.id)).where(*r.filtro()).group_by(dia).order_by(dia)
    ).all()
    return [VentaDia(fecha=str(d), ventas=v, ordenes=n) for d, v, n in filas]


@router.get("/por-categoria", response_model=list[VentaCategoria], summary="Ventas por categoría")
def por_categoria(r: Rango = Depends(), db: Session = Depends(get_db)):
    ventas = func.sum(OrdenItemDB.cantidad * OrdenItemDB.precio_unitario)
    filas = db.execute(
        select(ProductoDB.categoria, ventas, func.sum(OrdenItemDB.cantidad))
        .join(OrdenItemDB, OrdenItemDB.producto_id == ProductoDB.id)
        .join(OrdenDB, OrdenDB.id == OrdenItemDB.orden_id)
        .where(*r.filtro())
        .group_by(ProductoDB.categoria)
        .order_by(ventas.desc())
    ).all()
    return [VentaCategoria(categoria=c, ventas=v, unidades=u) for c, v, u in filas]


@router.get("/productos-top", response_model=list[ProductoTop], summary="Productos más vendidos")
def productos_top(
    r: Rango = Depends(),
    limite: int = Query(5, ge=1, le=50),
    por: str = Query("unidades", pattern="^(unidades|ventas)$"),
    db: Session = Depends(get_db),
):
    unidades = func.sum(OrdenItemDB.cantidad)
    ventas = func.sum(OrdenItemDB.cantidad * OrdenItemDB.precio_unitario)
    filas = db.execute(
        select(ProductoDB.id, ProductoDB.nombre, unidades, ventas)
        .join(OrdenItemDB, OrdenItemDB.producto_id == ProductoDB.id)
        .join(OrdenDB, OrdenDB.id == OrdenItemDB.orden_id)
        .where(*r.filtro())
        .group_by(ProductoDB.id, ProductoDB.nombre)
        .order_by((unidades if por == "unidades" else ventas).desc(), ProductoDB.id)
        .limit(limite)
    ).all()
    return [ProductoTop(producto_id=i, nombre=n, unidades=u, ventas=v) for i, n, u, v in filas]


@router.get("/horas", response_model=list[VentaHora], summary="Ventas por hora del día (horas pico)")
def por_hora(r: Rango = Depends(), db: Session = Depends(get_db)):
    hora = extract("hour", OrdenDB.fecha)
    filas = db.execute(
        select(hora, func.sum(OrdenDB.total), func.count(OrdenDB.id)).where(*r.filtro()).group_by(hora).order_by(hora)
    ).all()
    return [VentaHora(hora=int(h), ventas=v, ordenes=n) for h, v, n in filas]
