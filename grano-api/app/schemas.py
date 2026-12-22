"""Esquemas Pydantic (entrada/salida). Validación estricta: se rechazan campos extra."""

from datetime import date, datetime
from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")

Nombre = Field(min_length=1, max_length=100, description="Nombre (1 a 100 caracteres)")


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Pagina(BaseModel, Generic[T]):
    items: list[T]
    total: int = Field(description="Total de filas que cumplen los filtros")
    page: int
    size: int
    pages: int


class MetodoPago(str, Enum):
    card = "card"
    debit = "debit"
    qr = "qr"
    cash = "cash"


class EstadoOrden(str, Enum):
    completada = "completada"
    cancelada = "cancelada"


class EstadoStock(str, Enum):
    ok = "ok"
    bajo = "bajo"
    agotado = "agotado"


# ---------- Auth ----------
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Segundos hasta el vencimiento")
    role: str


class Yo(BaseModel):
    username: str
    role: str


# ---------- Categorías ----------
class CategoriaEntrada(Entrada):
    nombre: str = Field(min_length=1, max_length=50, examples=["coffee"])


class CategoriaSalida(Salida):
    id: int
    nombre: str


# ---------- Productos ----------
class ProductoEntrada(Entrada):
    nombre: str = Field(min_length=1, max_length=100, examples=["Flat white"])
    precio: int = Field(gt=0, le=10_000_000, description="Pesos argentinos, sin centavos", examples=[3800])
    categoria: str = Field(min_length=1, max_length=50, description="Debe existir en /categorias", examples=["coffee"])
    stock: int = Field(default=0, ge=0, le=1_000_000)
    stock_minimo: int = Field(default=0, ge=0, le=1_000_000)
    activo: bool = True


class ProductoParcial(Entrada):
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    precio: int | None = Field(default=None, gt=0, le=10_000_000)
    categoria: str | None = Field(default=None, min_length=1, max_length=50)
    stock_minimo: int | None = Field(default=None, ge=0, le=1_000_000)
    activo: bool | None = None


class ProductoSalida(Salida):
    id: int
    nombre: str
    precio: int
    categoria: str
    stock: int
    stock_minimo: int
    activo: bool


# ---------- Stock ----------
class StockSalida(Salida):
    id: int
    nombre: str
    categoria: str
    stock: int
    stock_minimo: int
    estado: EstadoStock


class AjusteStock(Entrada):
    cantidad: int = Field(
        ge=-1_000_000, le=1_000_000, description="Delta: positivo suma (reposición), negativo resta (merma)"
    )
    motivo: str | None = Field(default=None, max_length=200)

    @field_validator("cantidad")
    @classmethod
    def _no_cero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("La cantidad no puede ser 0")
        return v


# ---------- Órdenes ----------
class ItemEntrada(Entrada):
    producto_id: int = Field(gt=0)
    cantidad: int = Field(gt=0, le=100)


class OrdenEntrada(Entrada):
    metodo_pago: MetodoPago
    items: list[ItemEntrada] = Field(min_length=1, max_length=50)
    fecha: datetime | None = Field(default=None, description="Opcional (carga histórica). Por defecto, ahora.")


class ItemSalida(Salida):
    producto_id: int
    cantidad: int
    precio_unitario: int


class OrdenSalida(Salida):
    id: int
    fecha: datetime
    metodo_pago: str
    estado: str
    total: int
    items: list[ItemSalida]


# ---------- Estadísticas ----------
class ResumenVentas(BaseModel):
    desde: date
    hasta: date
    ventas: int
    ordenes: int
    ticket_promedio: int
    unidades: int


class VentaDia(BaseModel):
    fecha: date
    ventas: int
    ordenes: int


class VentaCategoria(BaseModel):
    categoria: str
    ventas: int
    unidades: int


class ProductoTop(BaseModel):
    producto_id: int
    nombre: str
    unidades: int
    ventas: int


class VentaHora(BaseModel):
    hora: int
    ventas: int
    ordenes: int
