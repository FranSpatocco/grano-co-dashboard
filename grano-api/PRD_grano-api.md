# PRD — Grano API (backend Python + IA de Grano & Co.)

## Resumen
Backend en Python para Grano & Co., el panel de gestión de cafetería que ya existe en Next.js + Firebase. Es un proyecto propio de portfolio para mostrar en entrevistas de backend Python + IA: API REST, base de datos relacional, tests, Docker y features de IA (resumen semanal y preguntas sobre el negocio con RAG).

## Objetivo
En 8 semanas, tener una API desplegada y documentada (Swagger) con tests en CI. Tiene que poder explicarse entera en una entrevista técnica.

## Alcance
**Incluye:**
- Una API REST para productos, stock, ventas y pedidos.
- Una base de datos PostgreSQL con migraciones.
- Autenticación con JWT y dos roles: dueño y empleado.
- Un resumen semanal generado con Claude, migrado desde Next.js a Python.
- Un chat "preguntale a tu negocio" con RAG sobre documentos y datos de ventas.
- Tests, Docker, CI en GitHub Actions y deploy.

**No incluye (por ahora):**
- Pagos.
- Multi-sucursal.
- App mobile.
- Panel de administración propio, porque se usa Swagger.

El frontend existente se conecta recién en la fase 6.

## Funcionalidades clave
- [Must] CRUD de productos y categorías, con validación en Pydantic.
- [Must] Registro de ventas, que descuenta el stock en una transacción.
- [Must] Alertas de stock bajo: `GET /stock/alerts`.
- [Must] Reportes: ventas por día y por producto, y horas pico, usando SQL con `GROUP BY`.
- [Must] Auth con JWT (login, rutas protegidas, roles).
- [Must] `POST /ai/weekly-summary`. Funciona así:
  - Claude devuelve una salida estructurada, validada con Pydantic.
  - La respuesta se guarda en caché en la base durante 24 h.
  - Tiene límite de uso por usuario.
  - Si la IA falla, hay un plan B por reglas.
- [Must] Tests con pytest, con un 70 % de cobertura o más sobre la lógica de negocio.
- [Should] RAG:
  - Subir documentos (recetas, proveedores, políticas).
  - Partirlos en fragmentos y generar embeddings guardados en pgvector.
  - `POST /ai/ask` responde citando de dónde sacó la información.
- [Should] Seed de datos falsos: 90 días de ventas realistas, para que los reportes y la IA tengan algo que analizar.
- [Could] Conectar el frontend de Next.js a la API en lugar de Firebase.
- [Could] Tool use: Claude consulta la API (ventas, stock) para responder preguntas con números reales.

## Stack recomendado
- **Python 3.12 + FastAPI.** Es lo que más aparece en las ofertas junior de Python + IA, y su documentación automática (Swagger) sirve para mostrar el proyecto en una entrevista.
- **Pydantic v2** para validar datos, igual que Zod en Grano.
- **PostgreSQL + SQLAlchemy 2.0 + Alembic.** Es el combo estándar en la industria y lo que más te preguntan.
- **pgvector** dentro del mismo Postgres para el RAG, sin sumar otra base de datos.
- **SDK `anthropic` de Python** para Claude, y **Voyage AI** para los embeddings: es el proveedor que recomienda Anthropic y tiene plan gratis.
- **uv** para dependencias, **ruff** para lint y formato, **pytest + httpx** para tests.
- **Docker Compose** para levantar la API y Postgres en local.
- **Deploy:** la API en **Render** (plan gratis) y la base en **Neon** (Postgres gratis con pgvector).

## Plan por semanas
1. Python base + FastAPI "hola mundo" + primer endpoint en memoria + Docker Compose con Postgres.
2. Modelos SQLAlchemy, migraciones Alembic y CRUD de productos y categorías.
3. Ventas con transacción y stock, alertas, script de seed de 90 días.
4. Reportes en SQL (agregaciones, horas pico) y auth con JWT y roles.
5. Tests con pytest y una base de prueba; CI en GitHub Actions; deploy en Render + Neon.
6. Resumen semanal con Claude: salida estructurada, caché, límite de uso y plan B.
7. RAG: carga de documentos, fragmentos, embeddings en pgvector y `/ai/ask` con citas.
8. Pulido: README con diagrama, demo en video y conexión con el frontend si da el tiempo.

## Requisitos no funcionales
- Las respuestas de error siguen un formato consistente.
- Los secretos van solo en variables de entorno, nunca en el repo.
- Los endpoints de reportes responden en menos de 300 ms con el seed.
- Hay logs básicos.
- El README tiene que permitir levantar todo con `docker compose up`.

## Pendientes / Preguntas abiertas
- Nombre del repo: propongo `grano-api`, separado del frontend.
- Sacar una API key de Anthropic y otra de Voyage, y fijar un tope de gasto en la consola.
- Definir qué documentos de ejemplo usar para el RAG (recetas y proveedores inventados).

## Próximo paso
El `CLAUDE.md` va al lado de este archivo, listo para la carpeta del proyecto.
