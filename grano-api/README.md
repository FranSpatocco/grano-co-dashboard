# Grano API

[Español](#español) · [English](#english)

---

## Español

API REST de **Grano & Co.**, la cafetería de especialidad del [dashboard Next.js](../README.md): catálogo, stock, ventas y estadísticas. Montos en pesos argentinos (ARS), enteros, sin centavos.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 / pydantic-settings · PostgreSQL (Neon) o SQLite · JWT (PyJWT) + bcrypt · slowapi · pytest · Docker.

### Arquitectura

```
app/
  main.py        fábrica de la app, middlewares (CORS, rate limit, headers de seguridad)
  config.py      Settings (pydantic-settings) desde variables de entorno
  database.py    engine/sesión SQLAlchemy
  models.py      Categoría, Producto, Orden, OrdenItem
  schemas.py     contratos Pydantic (extra="forbid", límites de longitud/rango)
  security.py    bcrypt + JWT        deps.py   autenticación y roles
  errors.py      formato de error uniforme
  pagination.py  paginación y orden seguro (lista blanca de campos)
  routers/       auth, productos, categorias, stock, ordenes, estadisticas, health
migrations/      Alembic (cadena completa, desde base vacía hasta head)
scripts/         seed.py (datos demo) · generate_secrets.py
tests/           pytest + TestClient + SQLite en memoria
```

### Cómo correrla

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                    # y completá los valores
python -m scripts.generate_secrets                      # imprime JWT_SECRET y ADMIN_PASSWORD_HASH para tu .env
alembic upgrade head                                    # migraciones
python -m scripts.seed                                  # (opcional) datos demo: carta, stock, 60 días de ventas
uvicorn app.main:app --reload                           # http://localhost:8000/docs
```

Con Docker (API + Postgres): `docker compose up --build` (lee tu `.env`; en el hash bcrypt duplicá cada `$` como `$$`).

Tests: `pytest` (usan SQLite en memoria y fijan su propio entorno: nunca tocan tu `.env` ni la base real).

### Configuración (`.env.example`)

| Variable | Descripción |
|---|---|
| `DATABASE_URL` | SQLite o Postgres (`postgresql+psycopg://...`) |
| `JWT_SECRET` | Secreto de firma, mínimo 32 caracteres (obligatorio) |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD_HASH` | Admin; la contraseña se guarda solo como hash bcrypt |
| `VIEWER_USERNAME` / `VIEWER_PASSWORD_HASH` | Usuario de solo lectura (opcional) |
| `PUBLIC_READ` | `true`: productos y categorías se leen sin token |
| `CORS_ORIGINS` | Orígenes permitidos separados por coma; `*` está prohibido |
| `RATE_LIMIT_DEFAULT` / `RATE_LIMIT_LOGIN` | Ej. `120/minute`, `5/minute` |
| `TIMEZONE` | Zona horaria del negocio para fechas y estadísticas |

### Autenticación y roles

`POST /auth/login` (form `username`/`password`) devuelve un JWT; se envía como `Authorization: Bearer <token>`. En `/docs`, botón **Authorize**.

| Recurso | Anónimo | `viewer` | `admin` |
|---|---|---|---|
| GET productos / categorías | sí (si `PUBLIC_READ=true`) | sí | sí |
| GET stock, órdenes, estadísticas | no | sí | sí |
| POST / PUT / PATCH / DELETE | no | no | sí |

### Endpoints

| Método y ruta | Descripción |
|---|---|
| `POST /auth/login`, `GET /auth/me` | Sesión |
| `GET/POST /productos`, `GET/PUT/PATCH/DELETE /productos/{id}` | Catálogo. Listado con `page`, `size`, `q`, `categoria`, `activo`, `precio_min`, `precio_max`, `stock_bajo`, `orden` (`-precio` = desc) |
| `GET/POST /categorias`, `GET/PUT/DELETE /categorias/{id}` | Categorías (renombrar actualiza los productos; no se borra si está en uso) |
| `GET /stock`, `GET /stock/alertas`, `PATCH /stock/{id}` | Inventario, alertas, ajuste por delta (reposición/merma) |
| `GET/POST /ordenes`, `GET /ordenes/{id}`, `POST /ordenes/{id}/cancelar` | Ventas. Filtros `desde`, `hasta`, `metodo_pago`, `estado`, `total_min` |
| `GET /estadisticas/resumen`, `/ventas-diarias`, `/por-categoria`, `/productos-top`, `/horas` | Agregaciones SQL (`desde`/`hasta`, por defecto 30 días) |
| `GET /health` | Estado del servicio y la base |

Errores con formato uniforme: `{"error": {"code": "validation_error", "message": "...", "details": [...]}}`.

### Ejemplos

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login -d "username=admin&password=TU_CLAVE" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl "localhost:8000/productos?categoria=coffee&orden=-precio&size=5"

curl -X POST localhost:8000/productos -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"nombre":"Flat white","precio":3800,"categoria":"coffee","stock":50,"stock_minimo":10}'

curl -X POST localhost:8000/ordenes -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"metodo_pago":"qr","items":[{"producto_id":1,"cantidad":2}]}'

curl localhost:8000/stock/alertas -H "Authorization: Bearer $TOKEN"
curl "localhost:8000/estadisticas/productos-top?limite=3" -H "Authorization: Bearer $TOKEN"
```

### Decisiones técnicas

- **Stock transaccional:** crear una orden valida y descuenta stock en una sola transacción, con `SELECT ... FOR UPDATE` en orden fijo de ids (sin sobreventa ni deadlocks en Postgres). El precio sale del catálogo, nunca del cliente. Cancelar devuelve el stock.
- **Ajustes de stock relativos (delta)**, no absolutos, para no pisar ventas concurrentes; `CHECK stock >= 0` en la base como segunda red.
- **Historial intacto:** un producto vendido no se borra (409); se desactiva con `PATCH {"activo": false}`.
- **JWT con bcrypt, sin tabla de usuarios:** para una cafetería con 1-2 cuentas alcanza con credenciales en el entorno. Se verifica la contraseña siempre (hash señuelo) para igualar tiempos, algoritmo fijado y `exp/sub/role` obligatorios. Si crecen los usuarios, el paso natural es una tabla `usuarios`.
- **Categoría como texto** en `productos` (esquema heredado); se valida contra `/categorias` y se mantiene sincronizada al renombrar. Una FK sería mejor a futuro (migración de datos).
- **Orden por lista blanca** y desempate por `id`: sin inyección por `orden=` y paginación estable.
- **Rate limit en memoria** (slowapi): válido para una instancia; con réplicas, apuntar a Redis.
- **Fechas** en hora local del negocio (`TIMEZONE`), para que las horas pico coincidan con la realidad.
- **Sin prefijo `/v1`** para mantener las rutas originales; se versionaría al romper contratos.
- Migraciones probadas desde base vacía y verificadas contra los modelos (sin diferencias pendientes).

---

## English

REST API for **Grano & Co.**, the specialty coffee shop behind the [Next.js dashboard](../README.md): catalog, stock, sales and statistics. Amounts are Argentine pesos (ARS), integers, no cents.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 / pydantic-settings · PostgreSQL (Neon) or SQLite · JWT (PyJWT) + bcrypt · slowapi · pytest · Docker.

### Architecture

See the tree above: `app/` (factory + middlewares, settings, models, strict Pydantic schemas, security, uniform errors, pagination, routers), `migrations/` (Alembic), `scripts/` (seed, secret generator), `tests/`.

### Run it

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                    # fill in the values
python -m scripts.generate_secrets                      # prints JWT_SECRET and ADMIN_PASSWORD_HASH for your .env
alembic upgrade head
python -m scripts.seed                                  # optional demo data (60 days of sales)
uvicorn app.main:app --reload                           # http://localhost:8000/docs
```

Docker (API + Postgres): `docker compose up --build` (escape each `$` in the bcrypt hash as `$$`). Tests: `pytest` (in-memory SQLite, isolated environment; never touches your `.env` or real database).

### Auth

`POST /auth/login` (form `username`/`password`) returns a JWT sent as `Authorization: Bearer <token>`. Roles: `admin` (read/write) and optional `viewer` (read only). Products and categories can be public (`PUBLIC_READ=true`); stock, orders and statistics always require a token; all writes require `admin`. CORS is an explicit allow-list (`CORS_ORIGINS`, wildcard rejected), login is rate-limited per IP, and all input is validated with strict Pydantic models (unknown fields rejected, length/range limits).

### Endpoints

Same table as above: `/auth`, `/productos`, `/categorias`, `/stock` (+`/alertas`), `/ordenes` (+`/{id}/cancelar`), `/estadisticas/{resumen,ventas-diarias,por-categoria,productos-top,horas}`, `/health`. Lists accept `page`, `size` (max 100), filters and `orden` (prefix `-` for descending). Errors share one shape: `{"error": {"code", "message", "details"}}`. Interactive docs at `/docs`.

### Examples

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login -d "username=admin&password=YOUR_PASSWORD" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl "localhost:8000/productos?categoria=coffee&orden=-precio&size=5"
curl -X POST localhost:8000/ordenes -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"metodo_pago":"qr","items":[{"producto_id":1,"cantidad":2}]}'
curl "localhost:8000/estadisticas/resumen" -H "Authorization: Bearer $TOKEN"
```

### Technical decisions

- **Transactional stock:** an order validates and decrements stock in one transaction using row locks in a fixed order (no overselling or deadlocks on Postgres); prices come from the catalog, never the client; cancelling restores stock. Stock adjustments are deltas, backed by a `CHECK stock >= 0`.
- **History is preserved:** sold products can't be deleted (409), only deactivated.
- **Env-based accounts with bcrypt + JWT** instead of a users table (1-2 accounts); constant-time-ish login, pinned algorithm, required claims. A `usuarios` table is the natural next step.
- **Whitelisted sorting** with an `id` tiebreaker: no injection through `orden=` and stable pagination.
- **In-memory rate limiting** (single instance); point slowapi at Redis when scaling out.
- **Known trade-off:** product category is stored as text (legacy schema), validated against `/categorias`; a foreign key would be the next migration.
