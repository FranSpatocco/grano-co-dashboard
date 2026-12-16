from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import lectura_catalogo, solo_admin
from app.models import CategoriaDB, ProductoDB
from app.pagination import PageParams, paginate, parse_order
from app.schemas import CategoriaEntrada, CategoriaSalida, Pagina

router = APIRouter(prefix="/categorias", tags=["Categorías"])

ORDEN = {"id": CategoriaDB.id, "nombre": CategoriaDB.nombre}


def _get_or_404(db: Session, categoria_id: int) -> CategoriaDB:
    cat = db.get(CategoriaDB, categoria_id)
    if cat is None:
        raise HTTPException(404, "Categoría no encontrada")
    return cat


def _nombre_libre(db: Session, nombre: str, excluir_id: int | None = None) -> None:
    stmt = select(CategoriaDB.id).where(func.lower(CategoriaDB.nombre) == nombre.lower())
    if excluir_id is not None:
        stmt = stmt.where(CategoriaDB.id != excluir_id)
    if db.scalar(stmt) is not None:
        raise HTTPException(409, "La categoría ya existe")


@router.get("", response_model=Pagina[CategoriaSalida], summary="Listar categorías", dependencies=[Depends(lectura_catalogo)])
def listar(
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=50, description="Búsqueda parcial por nombre"),
    orden: str = Query("nombre", description="Campo: id | nombre. Prefijo '-' = descendente"),
    db: Session = Depends(get_db),
):
    stmt = select(CategoriaDB)
    if q:
        stmt = stmt.where(CategoriaDB.nombre.ilike(f"%{q}%"))
    return paginate(db, stmt, params, parse_order(orden, ORDEN, "id"))


@router.get("/{categoria_id}", response_model=CategoriaSalida, summary="Obtener una categoría", dependencies=[Depends(lectura_catalogo)])
def obtener(categoria_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, categoria_id)


@router.post("", response_model=CategoriaSalida, status_code=201, summary="Crear categoría", dependencies=[Depends(solo_admin)])
def crear(datos: CategoriaEntrada, db: Session = Depends(get_db)):
    _nombre_libre(db, datos.nombre)
    nueva = CategoriaDB(nombre=datos.nombre)
    db.add(nueva)
    db.commit()
    return nueva


@router.put("/{categoria_id}", response_model=CategoriaSalida, summary="Renombrar categoría", dependencies=[Depends(solo_admin)])
def actualizar(categoria_id: int, datos: CategoriaEntrada, db: Session = Depends(get_db)):
    cat = _get_or_404(db, categoria_id)
    _nombre_libre(db, datos.nombre, categoria_id)
    # Los productos guardan el nombre de la categoría: se mantienen en sincronía.
    db.execute(update(ProductoDB).where(ProductoDB.categoria == cat.nombre).values(categoria=datos.nombre))
    cat.nombre = datos.nombre
    db.commit()
    return cat


@router.delete("/{categoria_id}", status_code=204, summary="Eliminar categoría", dependencies=[Depends(solo_admin)])
def eliminar(categoria_id: int, db: Session = Depends(get_db)):
    cat = _get_or_404(db, categoria_id)
    en_uso = db.scalar(select(func.count()).select_from(ProductoDB).where(ProductoDB.categoria == cat.nombre))
    if en_uso:
        raise HTTPException(409, f"La categoría tiene {en_uso} producto(s); reasignalos antes de eliminarla")
    db.delete(cat)
    db.commit()
    return Response(status_code=204)
