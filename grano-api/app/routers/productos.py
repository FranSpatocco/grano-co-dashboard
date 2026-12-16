from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import lectura_catalogo, solo_admin
from app.models import CategoriaDB, OrdenItemDB, ProductoDB
from app.pagination import PageParams, paginate, parse_order
from app.schemas import Pagina, ProductoEntrada, ProductoParcial, ProductoSalida

router = APIRouter(prefix="/productos", tags=["Productos"])

ORDEN = {
    "id": ProductoDB.id,
    "nombre": ProductoDB.nombre,
    "precio": ProductoDB.precio,
    "categoria": ProductoDB.categoria,
    "stock": ProductoDB.stock,
}


def _get_or_404(db: Session, producto_id: int) -> ProductoDB:
    p = db.get(ProductoDB, producto_id)
    if p is None:
        raise HTTPException(404, "Producto no encontrado")
    return p


def _validar_categoria(db: Session, nombre: str) -> None:
    if db.scalar(select(CategoriaDB.id).where(CategoriaDB.nombre == nombre)) is None:
        raise HTTPException(422, f"La categoría '{nombre}' no existe; crearla primero en /categorias")


@router.get("", response_model=Pagina[ProductoSalida], summary="Listar productos (paginado, filtrable, ordenable)", dependencies=[Depends(lectura_catalogo)])
def listar(
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100, description="Búsqueda parcial por nombre"),
    categoria: str | None = Query(None, max_length=50),
    activo: bool | None = None,
    precio_min: int | None = Query(None, ge=0),
    precio_max: int | None = Query(None, ge=0),
    stock_bajo: bool | None = Query(None, description="true: solo los que están en/bajo el stock mínimo"),
    orden: str = Query("id", description="Campo: id | nombre | precio | categoria | stock. Prefijo '-' = descendente"),
    db: Session = Depends(get_db),
):
    if precio_min is not None and precio_max is not None and precio_min > precio_max:
        raise HTTPException(422, "precio_min no puede ser mayor que precio_max")
    stmt = select(ProductoDB)
    if q:
        stmt = stmt.where(ProductoDB.nombre.ilike(f"%{q}%"))
    if categoria:
        stmt = stmt.where(ProductoDB.categoria == categoria)
    if activo is not None:
        stmt = stmt.where(ProductoDB.activo == activo)
    if precio_min is not None:
        stmt = stmt.where(ProductoDB.precio >= precio_min)
    if precio_max is not None:
        stmt = stmt.where(ProductoDB.precio <= precio_max)
    if stock_bajo is not None:
        cond = ProductoDB.stock <= ProductoDB.stock_minimo
        stmt = stmt.where(cond if stock_bajo else ~cond)
    return paginate(db, stmt, params, parse_order(orden, ORDEN, "id"))


@router.get("/{producto_id}", response_model=ProductoSalida, summary="Obtener un producto", dependencies=[Depends(lectura_catalogo)])
def obtener(producto_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, producto_id)


@router.post("", response_model=ProductoSalida, status_code=201, summary="Crear producto", dependencies=[Depends(solo_admin)])
def crear(datos: ProductoEntrada, db: Session = Depends(get_db)):
    _validar_categoria(db, datos.categoria)
    nuevo = ProductoDB(**datos.model_dump())
    db.add(nuevo)
    db.commit()
    return nuevo


@router.put("/{producto_id}", response_model=ProductoSalida, summary="Reemplazar un producto", dependencies=[Depends(solo_admin)])
def reemplazar(producto_id: int, datos: ProductoEntrada, db: Session = Depends(get_db)):
    p = _get_or_404(db, producto_id)
    _validar_categoria(db, datos.categoria)
    for campo, valor in datos.model_dump().items():
        setattr(p, campo, valor)
    db.commit()
    return p


@router.patch("/{producto_id}", response_model=ProductoSalida, summary="Actualizar campos de un producto", dependencies=[Depends(solo_admin)])
def actualizar(producto_id: int, datos: ProductoParcial, db: Session = Depends(get_db)):
    """Actualización parcial. El stock no se modifica acá: usar `PATCH /stock/{id}` (queda un único camino para mover stock)."""
    p = _get_or_404(db, producto_id)
    cambios = datos.model_dump(exclude_unset=True)
    if any(v is None for v in cambios.values()):
        raise HTTPException(422, "Los campos enviados no pueden ser null")
    if "categoria" in cambios:
        _validar_categoria(db, cambios["categoria"])
    for campo, valor in cambios.items():
        setattr(p, campo, valor)
    db.commit()
    return p


@router.delete("/{producto_id}", status_code=204, summary="Eliminar producto", dependencies=[Depends(solo_admin)])
def eliminar(producto_id: int, db: Session = Depends(get_db)):
    """Si el producto aparece en órdenes se rechaza con 409 (conservar el historial): desactivarlo con `PATCH {"activo": false}`."""
    p = _get_or_404(db, producto_id)
    vendido = db.scalar(select(func.count()).select_from(OrdenItemDB).where(OrdenItemDB.producto_id == producto_id))
    if vendido:
        raise HTTPException(409, "El producto tiene ventas registradas; desactivalo en lugar de borrarlo")
    db.delete(p)
    db.commit()
    return Response(status_code=204)
