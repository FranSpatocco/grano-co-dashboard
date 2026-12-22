import os

# El entorno se fija ANTES de importar la app: los tests nunca tocan la base real ni el .env.
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL="sqlite://",
    JWT_SECRET="test-secret-test-secret-test-secret-123",
    ADMIN_USERNAME="admin",
    VIEWER_USERNAME="lector",
    CORS_ORIGINS="http://localhost:3000",
    PUBLIC_READ="true",
    RATE_LIMIT_ENABLED="false",
)
import bcrypt  # noqa: E402

_hash = lambda pw: bcrypt.hashpw(pw.encode(), bcrypt.gensalt(4)).decode()  # noqa: E731
os.environ["ADMIN_PASSWORD_HASH"] = _hash("admin-pass-123")
os.environ["VIEWER_PASSWORD_HASH"] = _hash("viewer-pass-123")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture(autouse=True)
def _db():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _login(client, user, pw):
    r = client.post("/auth/login", data={"username": user, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return _login(client, "admin", "admin-pass-123")


@pytest.fixture
def viewer(client):
    return _login(client, "lector", "viewer-pass-123")


@pytest.fixture
def catalogo(client, admin):
    """Categoría 'coffee' y dos productos con stock."""
    client.post("/categorias", json={"nombre": "coffee"}, headers=admin)
    client.post("/categorias", json={"nombre": "pastry"}, headers=admin)
    a = client.post("/productos", headers=admin, json={"nombre": "Flat white", "precio": 3800, "categoria": "coffee", "stock": 10, "stock_minimo": 3}).json()
    b = client.post("/productos", headers=admin, json={"nombre": "Medialuna", "precio": 1300, "categoria": "pastry", "stock": 5, "stock_minimo": 5}).json()
    return a, b
