import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app import __version__
from app.config import get_settings
from app.errors import register_error_handlers
from app.ratelimit import limiter
from app.routers import auth, categorias, estadisticas, health, ordenes, productos, stock

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

DESCRIPTION = """
API REST de **Grano & Co.**, cafetería de especialidad: catálogo, stock, ventas y estadísticas.

* **Autenticación:** `POST /auth/login` devuelve un JWT; usalo como `Authorization: Bearer <token>`.
* **Roles:** `admin` (lectura/escritura) y `viewer` (solo lectura, opcional).
* **Catálogo** (productos y categorías) puede ser público (`PUBLIC_READ`); stock, órdenes y estadísticas siempre requieren token.
* **Errores** con formato uniforme `{"error": {"code", "message", "details"}}`.
* Montos en pesos argentinos (ARS), enteros y sin centavos.
"""

TAGS = [
    {"name": "Auth", "description": "Login y sesión (JWT)."},
    {"name": "Productos", "description": "Catálogo: CRUD, búsqueda, filtros, orden y paginación."},
    {"name": "Categorías", "description": "Categorías del catálogo."},
    {"name": "Stock", "description": "Inventario, alertas de stock bajo y ajustes."},
    {"name": "Órdenes", "description": "Ventas: el alta descuenta stock en una transacción."},
    {"name": "Estadísticas", "description": "Agregaciones SQL: KPIs, ventas por día/categoría/hora, top de productos."},
    {"name": "Sistema", "description": "Health check."},
]


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Grano API",
        version=__version__,
        description=DESCRIPTION,
        openapi_tags=TAGS,
        license_info={"name": "MIT"},
    )
    app.state.limiter = limiter
    register_error_handlers(app)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(SecurityHeaders)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )
    for r in (health.router, auth.router, productos.router, categorias.router, stock.router, ordenes.router, estadisticas.router):
        app.include_router(r)
    return app


app = create_app()
