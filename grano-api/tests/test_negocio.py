from datetime import datetime, timedelta


def orden(client, admin, items, pago="card", **extra):
    return client.post("/ordenes", headers=admin, json={"metodo_pago": pago, "items": items, **extra})


def test_crear_orden_descuenta_stock_y_calcula_total(client, admin, catalogo):
    a, b = catalogo
    r = orden(client, admin, [{"producto_id": a["id"], "cantidad": 2}, {"producto_id": b["id"], "cantidad": 1}])
    assert r.status_code == 201, r.text
    assert r.json()["total"] == 2 * 3800 + 1300 and len(r.json()["items"]) == 2
    assert client.get(f"/productos/{a['id']}").json()["stock"] == 8
    assert client.get(f"/productos/{b['id']}").json()["stock"] == 4


def test_items_repetidos_se_suman(client, admin, catalogo):
    a, _ = catalogo
    r = orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}, {"producto_id": a["id"], "cantidad": 2}])
    assert r.json()["items"][0]["cantidad"] == 3


def test_stock_insuficiente_es_atomico(client, admin, catalogo):
    a, b = catalogo
    r = orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}, {"producto_id": b["id"], "cantidad": 6}])
    assert r.status_code == 409
    assert client.get(f"/productos/{a['id']}").json()["stock"] == 10  # nada se descontó
    assert client.get("/ordenes", headers=admin).json()["total"] == 0


def test_orden_validaciones(client, admin, catalogo):
    a, _ = catalogo
    assert orden(client, admin, []).status_code == 422
    assert orden(client, admin, [{"producto_id": a["id"], "cantidad": 0}]).status_code == 422
    assert orden(client, admin, [{"producto_id": a["id"], "cantidad": 101}]).status_code == 422
    assert orden(client, admin, [{"producto_id": 999, "cantidad": 1}]).status_code == 422
    assert orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}], pago="bitcoin").status_code == 422
    assert orden(client, admin, [{"producto_id": a["id"], "cantidad": 1, "precio": 1}]).status_code == 422


def test_producto_inactivo_no_se_vende(client, admin, catalogo):
    a, _ = catalogo
    client.patch(f"/productos/{a['id']}", headers=admin, json={"activo": False})
    assert orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}]).status_code == 409


def test_cancelar_devuelve_stock(client, admin, catalogo):
    a, _ = catalogo
    o = orden(client, admin, [{"producto_id": a["id"], "cantidad": 4}]).json()
    r = client.post(f"/ordenes/{o['id']}/cancelar", headers=admin)
    assert r.json()["estado"] == "cancelada"
    assert client.get(f"/productos/{a['id']}").json()["stock"] == 10
    assert client.post(f"/ordenes/{o['id']}/cancelar", headers=admin).status_code == 409


def test_no_borrar_producto_vendido(client, admin, catalogo):
    a, _ = catalogo
    orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}])
    assert client.delete(f"/productos/{a['id']}", headers=admin).status_code == 409


def test_listar_ordenes_filtros(client, admin, catalogo):
    a, _ = catalogo
    ayer = (datetime.now() - timedelta(days=1)).replace(microsecond=0).isoformat()
    orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}], pago="qr")
    orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}], pago="cash", fecha=ayer)
    assert client.get("/ordenes", headers=admin).json()["total"] == 2
    assert client.get("/ordenes", headers=admin, params={"metodo_pago": "qr"}).json()["total"] == 1
    hoy = datetime.now().date().isoformat()
    assert client.get("/ordenes", headers=admin, params={"desde": hoy}).json()["total"] == 1
    assert client.get("/ordenes", headers=admin, params={"desde": "2030-01-02", "hasta": "2030-01-01"}).status_code == 422
    assert client.get("/ordenes/999", headers=admin).status_code == 404


def test_stock_listado_alertas_y_ajuste(client, admin, catalogo):
    a, b = catalogo
    alertas = client.get("/stock/alertas", headers=admin).json()
    assert [x["id"] for x in alertas] == [b["id"]] and alertas[0]["estado"] == "bajo"
    r = client.patch(f"/stock/{b['id']}", headers=admin, json={"cantidad": -5, "motivo": "merma"})
    assert r.json()["stock"] == 0 and r.json()["estado"] == "agotado"
    assert client.patch(f"/stock/{b['id']}", headers=admin, json={"cantidad": -1}).status_code == 409
    assert client.patch(f"/stock/{b['id']}", headers=admin, json={"cantidad": 0}).status_code == 422
    r = client.patch(f"/stock/{b['id']}", headers=admin, json={"cantidad": 20})
    assert r.json()["estado"] == "ok"
    assert client.get("/stock", headers=admin, params={"estado": "ok"}).json()["total"] == 2
    assert client.patch("/stock/999", headers=admin, json={"cantidad": 1}).status_code == 404


def test_estadisticas(client, admin, catalogo):
    a, b = catalogo
    orden(client, admin, [{"producto_id": a["id"], "cantidad": 2}, {"producto_id": b["id"], "cantidad": 1}])
    orden(client, admin, [{"producto_id": a["id"], "cantidad": 1}])
    cancel = orden(client, admin, [{"producto_id": a["id"], "cantidad": 3}]).json()
    client.post(f"/ordenes/{cancel['id']}/cancelar", headers=admin)  # no debe contar

    res = client.get("/estadisticas/resumen", headers=admin).json()
    assert res["ventas"] == 8900 + 3800 and res["ordenes"] == 2 and res["unidades"] == 4
    assert res["ticket_promedio"] == round(12700 / 2)
    dias = client.get("/estadisticas/ventas-diarias", headers=admin).json()
    assert len(dias) == 1 and dias[0]["ventas"] == 12700 and dias[0]["ordenes"] == 2
    cats = {c["categoria"]: c for c in client.get("/estadisticas/por-categoria", headers=admin).json()}
    assert cats["coffee"]["ventas"] == 3 * 3800 and cats["pastry"]["unidades"] == 1
    top = client.get("/estadisticas/productos-top", headers=admin, params={"limite": 1}).json()
    assert top == [{"producto_id": a["id"], "nombre": "Flat white", "unidades": 3, "ventas": 11400}]
    horas = client.get("/estadisticas/horas", headers=admin).json()
    assert sum(h["ordenes"] for h in horas) == 2


def test_estadisticas_rango_invalido(client, admin):
    assert client.get("/estadisticas/resumen", headers=admin, params={"desde": "2026-02-01", "hasta": "2026-01-01"}).status_code == 422
    assert client.get("/estadisticas/resumen", headers=admin, params={"desde": "2020-01-01", "hasta": "2026-01-01"}).status_code == 422
    assert client.get("/estadisticas/productos-top", headers=admin, params={"por": "x"}).status_code == 422
