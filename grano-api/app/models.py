from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, true
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class CategoriaDB(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(unique=True)


class ProductoDB(Base):
    __tablename__ = "productos"
    __table_args__ = (
        CheckConstraint("stock >= 0", name="ck_productos_stock_no_negativo"),
        CheckConstraint("stock_minimo >= 0", name="ck_productos_stock_minimo_no_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str]
    precio: Mapped[int]  # pesos argentinos, sin centavos
    categoria: Mapped[str] = mapped_column(server_default="sin clasificar")
    stock: Mapped[int] = mapped_column(server_default="0")
    stock_minimo: Mapped[int] = mapped_column(server_default="0")
    activo: Mapped[bool] = mapped_column(server_default=true())


class OrdenDB(Base):
    __tablename__ = "ordenes"
    __table_args__ = (Index("ix_ordenes_fecha", "fecha"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime)  # hora local del negocio
    metodo_pago: Mapped[str] = mapped_column(String(10))
    estado: Mapped[str] = mapped_column(String(12), server_default="completada")
    total: Mapped[int]

    items: Mapped[list["OrdenItemDB"]] = relationship(
        back_populates="orden", cascade="all, delete-orphan", order_by="OrdenItemDB.id"
    )


class OrdenItemDB(Base):
    __tablename__ = "orden_items"
    __table_args__ = (CheckConstraint("cantidad > 0", name="ck_orden_items_cantidad_positiva"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    orden_id: Mapped[int] = mapped_column(ForeignKey("ordenes.id", ondelete="CASCADE"), index=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), index=True)
    cantidad: Mapped[int]
    precio_unitario: Mapped[int]

    orden: Mapped[OrdenDB] = relationship(back_populates="items")
    producto: Mapped[ProductoDB] = relationship()
