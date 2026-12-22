import jwt

from app.config import get_settings


def test_login_ok(client):
    r = client.post("/auth/login", data={"username": "admin", "password": "admin-pass-123"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["role"] == "admin" and body["expires_in"] == 3600


def test_login_wrong_password_and_unknown_user(client):
    for user, pw in [("admin", "mala-clave"), ("nadie", "admin-pass-123")]:
        r = client.post("/auth/login", data={"username": user, "password": pw})
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "unauthorized"


def test_me(client, admin, viewer):
    assert client.get("/auth/me", headers=admin).json() == {"username": "admin", "role": "admin"}
    assert client.get("/auth/me", headers=viewer).json()["role"] == "viewer"
    assert client.get("/auth/me").status_code == 401


def test_invalid_and_expired_token(client):
    s = get_settings()
    assert client.get("/auth/me", headers={"Authorization": "Bearer basura"}).status_code == 401
    vencido = jwt.encode({"sub": "admin", "role": "admin", "exp": 1}, s.jwt_secret, s.jwt_algorithm)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {vencido}"}).status_code == 401
    firmado_mal = jwt.encode({"sub": "admin", "role": "admin", "exp": 9999999999}, "otra-clave-otra-clave-otra-clave-1", "HS256")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {firmado_mal}"}).status_code == 401


def test_alg_none_rejected(client):
    token = jwt.encode({"sub": "admin", "role": "admin", "exp": 9999999999}, None, algorithm="none")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_writes_need_admin(client, viewer):
    body = {"nombre": "x"}
    assert client.post("/categorias", json=body).status_code == 401
    assert client.post("/categorias", json=body, headers=viewer).status_code == 403


def test_public_read_catalog_but_private_business_data(client):
    assert client.get("/productos").status_code == 200
    assert client.get("/categorias").status_code == 200
    for ruta in ("/stock", "/stock/alertas", "/ordenes", "/estadisticas/resumen"):
        assert client.get(ruta).status_code == 401, ruta


def test_private_catalog_when_public_read_disabled(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "public_read", False)
    assert client.get("/productos").status_code == 401


def test_viewer_can_read_business_data(client, viewer):
    assert client.get("/stock", headers=viewer).status_code == 200
    assert client.get("/estadisticas/resumen", headers=viewer).status_code == 200


def test_rate_limit_login(client):
    from app.ratelimit import limiter

    limiter.enabled = True
    limiter.reset()
    try:
        codigos = [client.post("/auth/login", data={"username": "admin", "password": "x"}).status_code for _ in range(7)]
    finally:
        limiter.enabled = False
        limiter.reset()
    assert codigos[:5] == [401] * 5
    assert codigos[-1] == 429
