from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings, get_settings
from app.database import get_db
from app.deps import solo_admin, usuario_actual
from app.models import OrdenDB, OrdenItemDB, ProductoDB
from app.pagination import PageParams, paginate, parse_order
from app.schemas import EstadoOrden, MetodoPago, OrdenEntrada, OrdenSalida, Pagina

router = APIRouter(prefix="/ordenes", tags=["Órdenes"])

ORDEN = {"id": OrdenDB.id, "fecha": OrdenDB.fecha, "total": OrdenDB.total}


def _get_or_404(db: Session, orden_id: int) -> OrdenDB:
    o = db.scalar(select(OrdenDB).where(OrdenDB.id == orden_id).options(selectinload(OrdenDB.items)))
    if o is None:
        raise HTTPException(404, "Orden no encontrada")
    return o


@router.get("", response_model=Pagina[OrdenSalida], summary="Listar órdenes", dependencies=[Depends(usuario_actual)])
def listar(
    params: PageParams = Depends(),
    desde: date | None = Query(None, description="Fecha inicial (inclusive)"),
    hasta: date | None = Query(None, description="Fecha final (inclusive)"),
    metodo_pago: MetodoPago | None = None,
    estado: EstadoOrden | None = None,
    total_min: int | None = Query(None, ge=0),
    orden: str = Query("-fecha", description="Campo: id | fecha | total. Prefijo '-' = descendente"),
    db: Session = Depends(get_db),
):
    if desde and hasta and desde > hasta:
        raise HTTPException(422, "desde no puede ser posterior a hasta")
    stmt = select(OrdenDB).options(selectinload(OrdenDB.items))
    if desde:
        stmt = stmt.where(OrdenDB.fecha >= datetime.combine(desde, time.min))
    if hasta:
        stmt = stmt.where(OrdenDB.fecha < datetime.combine(hasta + timedelta(days=1), time.min))
    if metodo_pago:
        stmt = stmt.where(OrdenDB.metodo_pago == metodo_pago.value)
    if estado:
        stmt = stmt.where(OrdenDB.estado == estado.value)
    if total_min is not None:
        stmt = stmt.where(OrdenDB.total >= total_min)
    return paginate(db, stmt, params, parse_order(orden, ORDEN, "id"))


@router.get("/{orden_id}", response_model=OrdenSalida, summary="Obtener una orden", dependencies=[Depends(usuario_actual)])
def obtener(orden_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, orden_id)


@router.post("", response_model=OrdenSalida, status_code=201, summary="Registrar una venta", dependencies=[Depends(solo_admin)])
def crear(datos: OrdenEntrada, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Crea la orden y descuenta el stock en **una sola transacción**: o se aplica todo o nada.
    Los precios se toman del catálogo en este momento (no del cliente). Ítems repetidos se suman."""
    cantidades: dict[int, int] = {}
    for it in datos.items:
        cantidades[it.producto_id] = cantidades.get(it.producto_id, 0) + it.cantidad

    # Bloqueo de filas en orden fijo (evita deadlocks y sobreventa concurrente en Postgres).
    productos = {
        p.id: p
        for p in db.scalars(
            select(ProductoDB).where(ProductoDB.id.in_(cantidades)).order_by(ProductoDB.id).with_for_update()
        )
    }
    faltantes = sorted(set(cantidades) - set(productos))
    if faltantes:
        raise HTTPException(422, f"Productos inexistentes: {faltantes}")
    for pid, cant in cantidades.items():
        p = productos[pid]
        if not p.activo:
            raise HTTPException(409, f"'{p.nombre}' no está disponible")
        if p.stock < cant:
            raise HTTPException(409, f"Stock insuficiente de '{p.nombre}': hay {p.stock}, se piden {cant}")

    orden = OrdenDB(
        fecha=datos.fecha.replace(tzinfo=None) if datos.fecha else datetime.now(ZoneInfo(settings.timezone)).replace(tzinfo=None),
        metodo_pago=datos.metodo_pago.value,
        estado=EstadoOrden.completada.value,
        total=0,
    )
    for pid, cant in cantidades.items():
        p = productos[pid]
        p.stock -= cant
        orden.items.append(OrdenItemDB(producto_id=pid, cantidad=cant, precio_unitario=p.precio))
        orden.total += p.precio * cant
    db.add(orden)
    db.commit()
    return orden


@router.post("/{orden_id}/cancelar", response_model=OrdenSalida, summary="Cancelar una orden y devolver el stock", dependencies=[Depends(solo_admin)])
def cancelar(orden_id: int, db: Session = Depends(get_db)):
    orden = _get_or_404(db, orden_id)
    if orden.estado == EstadoOrden.cancelada.value:
        raise HTTPException(409, "La orden ya está cancelada")
    ids = sorted(i.producto_id for i in orden.items)
    productos = {p.id: p for p in db.scalars(select(ProductoDB).where(ProductoDB.id.in_(ids)).order_by(ProductoDB.id).with_for_update())}
    for it in orden.items:
        productos[it.producto_id].stock += it.cantidad
    orden.estado = EstadoOrden.cancelada.value
    db.commit()
    return orden
