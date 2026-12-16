"""Carga datos demo: categorías, carta de Grano & Co., stock y ~60 días de ventas.

Uso:
    python -m scripts.seed              # agrega datos si la base está vacía
    python -m scripts.seed --reset      # borra órdenes/productos/categorías y recarga
    python -m scripts.seed --days 30

Es determinístico (misma semilla, mismos datos). Por seguridad, si DATABASE_URL no es
SQLite ni localhost exige --force-remote.
"""

import argparse
import os
import random
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.models import CategoriaDB, OrdenDB, OrdenItemDB, ProductoDB

# (nombre, categoría, precio ARS, peso de popularidad, stock inicial, stock mínimo)
CARTA = [
    ("Espresso", "coffee", 2500, 5, 120, 30),
    ("Cortado", "coffee", 3000, 6, 120, 30),
    ("Flat white", "coffee", 3800, 10, 150, 40),
    ("Latte", "coffee", 3900, 7, 120, 30),
    ("Cappuccino", "coffee", 3700, 5, 100, 30),
    ("Filtrado V60", "coffee", 4000, 3, 60, 15),
    ("Medialuna", "pastry", 1300, 8, 200, 60),
    ("Croissant de almendras", "pastry", 4200, 3, 40, 12),
    ("Budín de limón", "pastry", 3200, 2.5, 30, 10),
    ("Chipá x4", "pastry", 3000, 2.5, 50, 15),
    ("Tostado de jamón y queso", "sandwich", 6500, 3.2, 50, 15),
    ("Sándwich de pollo y palta", "sandwich", 9800, 2, 30, 10),
    ("Focaccia de vegetales", "sandwich", 8500, 1.6, 25, 8),
    ("Cold brew", "cold", 4500, 3.2, 60, 20),
    ("Limonada de jengibre", "cold", 3800, 2.2, 50, 15),
    ("Iced latte", "cold", 4600, 1.8, 50, 15),
    ("Café en grano Huila 250 g", "beans", 16500, 0.7, 25, 8),
    ("Café en grano Etiopía 250 g", "beans", 19000, 0.5, 20, 8),
]
PAGOS = ["card", "debit", "qr", "cash"]
PESO_PAGOS = [4, 3, 3, 2]
# Horas pico: desayuno (8-10) y merienda (16-18).
PESO_HORAS = {8: 7, 9: 9, 10: 6, 11: 3, 12: 5, 13: 5, 14: 3, 15: 4, 16: 8, 17: 8, 18: 5, 19: 2}


def es_local(url: str) -> bool:
    u = make_url(url)
    return u.get_backend_name() == "sqlite" or (u.host or "") in ("localhost", "127.0.0.1", "db")


def seed(session: Session, days: int, rng: random.Random, now: datetime) -> tuple[int, int]:
    for nombre in sorted({c[1] for c in CARTA}):
        session.add(CategoriaDB(nombre=nombre))
    productos = [
        ProductoDB(nombre=n, categoria=c, precio=p, stock=s, stock_minimo=m, activo=True)
        for n, c, p, _w, s, m in CARTA
    ]
    session.add_all(productos)
    session.flush()
    pesos = [c[3] for c in CARTA]
    horas, ph = list(PESO_HORAS), list(PESO_HORAS.values())

    n_ordenes = 0
    for d in range(days, 0, -1):
        dia = (now - timedelta(days=d)).replace(hour=0, minute=0, second=0, microsecond=0)
        base = 55 if dia.weekday() >= 5 else 42  # más movimiento en fin de semana
        for _ in range(max(10, int(rng.gauss(base, 7)))):
            elegidos: dict[int, int] = {}
            for p in rng.choices(productos, weights=pesos, k=rng.choice([1, 1, 2, 2, 3])):
                elegidos[p.id] = elegidos.get(p.id, 0) + rng.choice([1, 1, 1, 2])
            orden = OrdenDB(
                fecha=dia + timedelta(hours=rng.choices(horas, ph)[0], minutes=rng.randint(0, 59)),
                metodo_pago=rng.choices(PAGOS, PESO_PAGOS)[0],
                estado="completada",
                total=0,
            )
            for pid, cant in elegidos.items():
                prod = next(p for p in productos if p.id == pid)
                orden.items.append(OrdenItemDB(producto_id=pid, cantidad=cant, precio_unitario=prod.precio))
                orden.total += prod.precio * cant
            session.add(orden)
            n_ordenes += 1
    # El stock actual refleja una reposición reciente, con algunos productos justos para mostrar alertas.
    for p in productos:
        p.stock = max(0, p.stock_minimo + rng.randint(-p.stock_minimo, p.stock_minimo * 3))
    session.commit()
    return len(productos), n_ordenes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reset", action="store_true", help="borra los datos existentes antes de cargar")
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--force-remote", action="store_true", help="permitir bases que no son locales")
    args = ap.parse_args()

    load_dotenv()
    url = os.getenv("DATABASE_URL")
    if not url:
        print("Falta DATABASE_URL", file=sys.stderr)
        return 1
    if not es_local(url) and not args.force_remote:
        print("DATABASE_URL no es local: se rechaza cargar datos demo. Usá --force-remote si es intencional.", file=sys.stderr)
        return 1

    engine = create_engine(url)
    with Session(engine) as session:
        if args.reset:
            for model in (OrdenItemDB, OrdenDB, ProductoDB, CategoriaDB):
                session.execute(delete(model))
            session.commit()
        elif session.scalar(select(func.count()).select_from(ProductoDB)):
            print("La base ya tiene productos; usá --reset para recargar.", file=sys.stderr)
            return 1
        now = datetime.now(ZoneInfo(os.getenv("TIMEZONE", "America/Argentina/Buenos_Aires"))).replace(tzinfo=None)
        n_prod, n_ord = seed(session, args.days, random.Random(42), now)
    print(f"Listo: {n_prod} productos, {n_ord} órdenes en {args.days} días.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
