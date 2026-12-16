from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import solo_admin, usuario_actual
from app.models import ProductoDB
from app.pagination import PageParams, paginate, parse_order
from app.schemas import AjusteStock, EstadoStock, Pagina, StockSalida

router = APIRouter(prefix="/stock", tags=["Stock"])

ORDEN = {
    "id": ProductoDB.id,
    "nombre": ProductoDB.nombre,
    "stock": ProductoDB.stock,
    "categoria": ProductoDB.categoria,
}


def estado_de(p: ProductoDB) -> EstadoStock:
    if p.stock <= 0:
        return EstadoStock.agotado
    return EstadoStock.bajo if p.stock <= p.stock_minimo else EstadoStock.ok


def _salida(p: ProductoDB) -> StockSalida:
    return StockSalida(
        id=p.id, nombre=p.nombre, categoria=p.categoria, stock=p.stock, stock_minimo=p.stock_minimo, estado=estado_de(p)
    )


def _filtrar_estado(stmt, estado: EstadoStock):
    if estado == EstadoStock.agotado:
        return stmt.where(ProductoDB.stock <= 0)
    if estado == EstadoStock.bajo:
        return stmt.where(ProductoDB.stock > 0, ProductoDB.stock <= ProductoDB.stock_minimo)
    return stmt.where(ProductoDB.stock > ProductoDB.stock_minimo)


@router.get("", response_model=Pagina[StockSalida], summary="Inventario actual", dependencies=[Depends(usuario_actual)])
def listar(
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    categoria: str | None = Query(None, max_length=50),
    estado: EstadoStock | None = None,
    orden: str = Query("nombre", description="Campo: id | nombre | stock | categoria. Prefijo '-' = descendente"),
    db: Session = Depends(get_db),
):
    stmt = select(ProductoDB).where(ProductoDB.activo.is_(True))
    if q:
        stmt = stmt.where(ProductoDB.nombre.ilike(f"%{q}%"))
    if categoria:
        stmt = stmt.where(ProductoDB.categoria == categoria)
    if estado:
        stmt = _filtrar_estado(stmt, estado)
    page = paginate(db, stmt, params, parse_order(orden, ORDEN, "id"))
    page["items"] = [_salida(p) for p in page["items"]]
    return page


@router.get("/alertas", response_model=list[StockSalida], summary="Productos con stock bajo o agotado", dependencies=[Depends(usuario_actual)])
def alertas(db: Session = Depends(get_db)):
    """Productos activos en o bajo su stock mínimo, los más críticos primero."""
    ratio = case((ProductoDB.stock_minimo > 0, ProductoDB.stock * 1.0 / ProductoDB.stock_minimo), else_=0)
    filas = db.scalars(
        select(ProductoDB)
        .where(ProductoDB.activo.is_(True), ProductoDB.stock <= ProductoDB.stock_minimo)
        .order_by(ProductoDB.stock.asc(), ratio.asc(), ProductoDB.id)
    ).all()
    return [_salida(p) for p in filas]


@router.patch("/{producto_id}", response_model=StockSalida, summary="Ajustar stock (reposición o merma)", dependencies=[Depends(solo_admin)])
def ajustar(producto_id: int, ajuste: AjusteStock, db: Session = Depends(get_db)):
    """Suma o resta unidades. Es un ajuste relativo (delta), no absoluto, para evitar pisar ventas concurrentes."""
    p = db.scalar(select(ProductoDB).where(ProductoDB.id == producto_id).with_for_update())
    if p is None:
        raise HTTPException(404, "Producto no encontrado")
    if p.stock + ajuste.cantidad < 0:
        raise HTTPException(409, f"Stock insuficiente: hay {p.stock} y se piden {-ajuste.cantidad}")
    p.stock += ajuste.cantidad
    db.commit()
    return _salida(p)
