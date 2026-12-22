def test_categoria_crud(client, admin):
    r = client.post("/categorias", json={"nombre": "coffee"}, headers=admin)
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.post("/categorias", json={"nombre": "COFFEE"}, headers=admin).status_code == 409
    assert client.get(f"/categorias/{cid}").json()["nombre"] == "coffee"
    assert client.put(f"/categorias/{cid}", json={"nombre": "cafe"}, headers=admin).json()["nombre"] == "cafe"
    assert client.get("/categorias/999").status_code == 404
    assert client.delete(f"/categorias/{cid}", headers=admin).status_code == 204
    assert client.get(f"/categorias/{cid}").status_code == 404


def test_rename_categoria_updates_products(client, admin, catalogo):
    cid = client.get("/categorias", params={"q": "coffee"}).json()["items"][0]["id"]
    client.put(f"/categorias/{cid}", json={"nombre": "cafes"}, headers=admin)
    assert client.get("/productos", params={"categoria": "cafes"}).json()["total"] == 1


def test_delete_categoria_in_use(client, admin, catalogo):
    cid = client.get("/categorias", params={"q": "coffee"}).json()["items"][0]["id"]
    assert client.delete(f"/categorias/{cid}", headers=admin).status_code == 409


def test_producto_crud(client, admin, catalogo):
    a, _ = catalogo
    assert client.get(f"/productos/{a['id']}").json()["nombre"] == "Flat white"
    r = client.put(f"/productos/{a['id']}", headers=admin, json={"nombre": "Flat White", "precio": 4000, "categoria": "coffee"})
    assert r.status_code == 200 and r.json()["precio"] == 4000
    r = client.patch(f"/productos/{a['id']}", headers=admin, json={"activo": False})
    assert r.json()["activo"] is False and r.json()["precio"] == 4000
    assert client.delete(f"/productos/{a['id']}", headers=admin).status_code == 204
    assert client.get(f"/productos/{a['id']}").status_code == 404
    assert client.delete("/productos/999", headers=admin).status_code == 404


def test_producto_categoria_inexistente(client, admin):
    r = client.post("/productos", headers=admin, json={"nombre": "X", "precio": 100, "categoria": "nope"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_producto_validaciones(client, admin, catalogo):
    base = {"nombre": "X", "precio": 100, "categoria": "coffee"}
    malos = [
        {**base, "precio": 0},
        {**base, "precio": -5},
        {**base, "precio": "caro"},
        {**base, "nombre": ""},
        {**base, "nombre": "   "},
        {**base, "nombre": "a" * 101},
        {**base, "stock": -1},
        {**base, "extra": 1},  # campos desconocidos prohibidos
        {"nombre": "X"},
    ]
    for body in malos:
        r = client.post("/productos", headers=admin, json=body)
        assert r.status_code == 422, body
        err = r.json()["error"]
        assert err["code"] == "validation_error" and isinstance(err["details"], list)


def test_patch_rechaza_null_y_stock(client, admin, catalogo):
    a, _ = catalogo
    assert client.patch(f"/productos/{a['id']}", headers=admin, json={"precio": None}).status_code == 422
    assert client.patch(f"/productos/{a['id']}", headers=admin, json={"stock": 99}).status_code == 422


def test_listado_paginacion_filtros_orden(client, admin, catalogo):
    for i in range(5):
        client.post("/productos", headers=admin, json={"nombre": f"Extra {i}", "precio": 1000 + i, "categoria": "pastry"})
    r = client.get("/productos", params={"size": 3, "page": 2}).json()
    assert r["total"] == 7 and r["pages"] == 3 and len(r["items"]) == 3 and r["page"] == 2
    ids = [p["id"] for p in client.get("/productos", params={"size": 100}).json()["items"]]
    assert ids == sorted(ids)
    precios = [p["precio"] for p in client.get("/productos", params={"orden": "-precio"}).json()["items"]]
    assert precios == sorted(precios, reverse=True)
    assert client.get("/productos", params={"q": "flat"}).json()["total"] == 1
    assert client.get("/productos", params={"categoria": "pastry"}).json()["total"] == 6
    assert client.get("/productos", params={"precio_min": 3000}).json()["total"] == 1
    assert client.get("/productos", params={"stock_bajo": True}).json()["total"] == 6  # Medialuna (5<=5) + 5 extras sin stock
    assert client.get("/productos", params={"precio_min": 10, "precio_max": 5}).status_code == 422


def test_paginacion_y_orden_invalidos(client):
    assert client.get("/productos", params={"size": 101}).status_code == 422
    assert client.get("/productos", params={"page": 0}).status_code == 422
    assert client.get("/productos", params={"orden": "password"}).status_code == 422


def test_error_404_y_ruta_inexistente_uniformes(client):
    for r in (client.get("/productos/999"), client.get("/no-existe")):
        assert r.status_code == 404 and set(r.json()["error"]) == {"code", "message", "details"}


def test_cors(client):
    ok = client.options("/productos", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    mal = client.options("/productos", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in mal.headers


def test_health_y_headers(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.headers["x-content-type-options"] == "nosniff"
