from datetime import datetime, timedelta, timezone

from app.database.session import SessionLocal
from app.models.entities import Dish, Order, OrderConfirmation, Restaurant
from app.services.order_lifecycle import transition_order


def _eval_headers(client, diet="nonveg", allergens=None, city="Bengaluru", budget=1000):
    r = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_stats_and_official_dataset_preserved(client):
    stats = client.get("/api/stats").json()
    assert stats["restaurants_count"] == 120
    assert stats["dishes_count"] == 3000
    assert stats["cities_count"] == 6
    assert stats["open_restaurants_count"] == 111

    menu = client.get("/api/restaurants/R001/menu").json()
    assert menu["restaurant"]["id"] == "R001"
    assert menu["total_dishes"] == 25
    assert any(d["id"] == "D0001" for d in menu["dishes"])
    assert all(d["eta_minutes"] >= d["prep_minutes"] for d in menu["dishes"])


def test_closed_restaurant_rejected(client):
    headers = _eval_headers(client, diet="nonveg")
    with SessionLocal() as db:
        closed_rest = db.query(Restaurant).filter(Restaurant.is_open.is_(False)).first()
        dish = db.query(Dish).filter(Dish.restaurant_id == closed_rest.id).first()
        closed_dish_id = dish.id

    res = client.post("/api/cart/items", headers=headers, json={"dish_id": closed_dish_id, "quantity": 1})
    assert res.status_code == 409
    assert res.json()["detail"]["code"] == "RESTAURANT_CLOSED"


def test_full_order_lifecycle_confirmation_and_isolation(client):
    u1_headers = _eval_headers(client, diet="nonveg", city="Bengaluru")
    u2_headers = _eval_headers(client, diet="nonveg", city="Bengaluru")

    # Add D0001 (from open R001)
    add = client.post("/api/cart/items", headers=u1_headers, json={"dish_id": "D0001", "quantity": 1})
    assert add.status_code == 200
    assert add.json()["subtotal"] == 343

    # Preview generates single-use confirmation_id (not yet approved!)
    prev = client.post("/api/orders/preview", headers=u1_headers, json={})
    assert prev.status_code == 200
    cid = prev.json()["confirmation_id"]
    assert cid.startswith("CFM-")
    assert prev.json()["user_approved_at"] is None
    assert prev.json()["high_value_approved_at"] is None

    # Placement without user approval -> rejected!
    unapproved = client.post("/api/orders", headers=u1_headers, json={"confirmation_id": cid})
    assert unapproved.status_code == 409
    assert unapproved.json()["detail"]["code"] == "USER_APPROVAL_REQUIRED"

    # Cross-user approval & placement rejected
    cross_approve = client.post(f"/api/orders/{cid}/approve", headers=u2_headers, json={"high_value_approved": False})
    assert cross_approve.status_code == 403
    cross = client.post("/api/orders", headers=u2_headers, json={"confirmation_id": cid})
    assert cross.status_code == 403

    # Missing/invalid confirmation rejected
    bad = client.post("/api/orders", headers=u1_headers, json={"confirmation_id": "CFM-INVALID-000"})
    assert bad.status_code == 404

    # Explicit user approval succeeds and persists timestamp
    appr = client.post(f"/api/orders/{cid}/approve", headers=u1_headers, json={"high_value_approved": False})
    assert appr.status_code == 200
    assert appr.json()["approved"] is True
    assert appr.json()["user_approved"] is True
    assert appr.json()["user_approved_at"] is not None
    assert appr.json()["high_value_approved"] is False

    # Valid placement succeeds after approval
    placed = client.post("/api/orders", headers=u1_headers, json={"confirmation_id": cid})
    assert placed.status_code == 201
    order_id = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    # Replay of same confirmation rejected on both approve and place
    replay_approve = client.post(f"/api/orders/{cid}/approve", headers=u1_headers, json={})
    assert replay_approve.status_code == 409
    assert replay_approve.json()["detail"]["code"] == "CONFIRMATION_ALREADY_USED"
    replay = client.post("/api/orders", headers=u1_headers, json={"confirmation_id": cid})
    assert replay.status_code == 409

    # Cart is emptied after order placement
    cart_after = client.get("/api/cart", headers=u1_headers).json()
    assert cart_after["item_count"] == 0

    # Cross-user tracking and cancellation rejected
    assert client.get(f"/api/orders/{order_id}/track", headers=u2_headers).status_code == 403
    assert client.post(f"/api/orders/{order_id}/cancel", headers=u2_headers).status_code == 403

    # Owner can track and cancel in PLACED state
    tr = client.get(f"/api/orders/{order_id}/track", headers=u1_headers)
    assert tr.status_code == 200
    assert tr.json()["can_cancel"] is True

    cancel = client.post(f"/api/orders/{order_id}/cancel", headers=u1_headers, json={"reason": "Changed mind"})
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "CANCELLED"
    assert len(cancel.json()["status_history"]) == 2


def test_modified_cart_invalidates_confirmation_and_expired_rejected(client):
    headers = _eval_headers(client, diet="nonveg")
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    cid = client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]

    # Approve first, THEN modify cart -> both approve and place MUST fail with CART_MODIFIED
    assert client.post(f"/api/orders/{cid}/approve", headers=headers, json={}).status_code == 200
    client.put("/api/cart/items/D0001", headers=headers, json={"quantity": 2})

    mod_approve = client.post(f"/api/orders/{cid}/approve", headers=headers, json={})
    assert mod_approve.status_code == 409
    assert mod_approve.json()["detail"]["code"] == "CART_MODIFIED"

    mod = client.post("/api/orders", headers=headers, json={"confirmation_id": cid})
    assert mod.status_code == 409
    assert mod.json()["detail"]["code"] == "CART_MODIFIED"

    # Fresh preview then expire it in DB -> both approve and place MUST fail with 410
    cid2 = client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]
    with SessionLocal() as db:
        conf = db.query(OrderConfirmation).filter(OrderConfirmation.id == cid2).first()
        conf.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    exp_approve = client.post(f"/api/orders/{cid2}/approve", headers=headers, json={})
    assert exp_approve.status_code == 410
    assert exp_approve.json()["detail"]["code"] == "CONFIRMATION_EXPIRED"

    exp = client.post("/api/orders", headers=headers, json={"confirmation_id": cid2})
    assert exp.status_code == 410
    assert exp.json()["detail"]["code"] == "CONFIRMATION_EXPIRED"


def test_high_value_order_requires_persistent_secondary_approval(client):
    headers = _eval_headers(client, diet="nonveg")
    # 7 * 343 = ₹2401 > ₹2000
    add = client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 7})
    assert add.status_code == 200
    assert add.json()["requires_high_value_confirm"] is True

    prev = client.post("/api/orders/preview", headers=headers, json={}).json()
    assert prev["requires_high_value_confirm"] is True
    cid = prev["confirmation_id"]

    # 1. Passing high_value_confirm=True with NO approval at all -> rejected (USER_APPROVAL_REQUIRED)
    bypass0 = client.post("/api/orders", headers=headers, json={"confirmation_id": cid, "high_value_confirm": True})
    assert bypass0.status_code == 409
    assert bypass0.json()["detail"]["code"] == "USER_APPROVAL_REQUIRED"

    # 2. Normal approval ONLY (high_value_approved=False) -> records user_approved_at, NOT high_value_approved_at
    partial = client.post(f"/api/orders/{cid}/approve", headers=headers, json={"high_value_approved": False})
    assert partial.status_code == 200
    assert partial.json()["approved"] is False
    assert partial.json()["user_approved"] is True
    assert partial.json()["high_value_approved"] is False

    # 3. Attempting place_order with ONLY high_value_confirm=True -> MUST still be rejected!
    bypass1 = client.post("/api/orders", headers=headers, json={"confirmation_id": cid, "high_value_confirm": True})
    assert bypass1.status_code == 409
    assert bypass1.json()["detail"]["code"] == "HIGH_VALUE_APPROVAL_REQUIRED"

    # 4. Separate explicit high-value approval records high_value_approved_at
    hv_appr = client.post(f"/api/orders/{cid}/approve", headers=headers, json={"high_value_approved": True})
    assert hv_appr.status_code == 200
    assert hv_appr.json()["approved"] is True
    assert hv_appr.json()["high_value_approved"] is True
    assert hv_appr.json()["high_value_approved_at"] is not None

    # 5. Placement without high_value_confirm=True flag -> still rejected
    blocked = client.post("/api/orders", headers=headers, json={"confirmation_id": cid, "high_value_confirm": False})
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    # 6. Placement with persisted approval + high_value_confirm=True -> succeeds!
    ok = client.post("/api/orders", headers=headers, json={"confirmation_id": cid, "high_value_confirm": True})
    assert ok.status_code == 201
    assert ok.json()["total_amount"] > 2000


def test_order_lifecycle_state_machine(client):
    headers = _eval_headers(client, diet="nonveg")
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    cid = client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]
    assert client.post(f"/api/orders/{cid}/approve", headers=headers, json={}).status_code == 200
    order_id = client.post("/api/orders", headers=headers, json={"confirmation_id": cid}).json()["id"]

    with SessionLocal() as db:
        order = db.query(Order).filter(Order.id == order_id).first()
        transition_order(db, order, "ACCEPTED")
        transition_order(db, order, "PREPARING")
        db.commit()

    # Cannot cancel once PREPARING
    res = client.post(f"/api/orders/{order_id}/cancel", headers=headers)
    assert res.status_code == 409
    assert res.json()["detail"]["code"] == "ORDER_NOT_CANCELLABLE"

    with SessionLocal() as db:
        order = db.query(Order).filter(Order.id == order_id).first()
        transition_order(db, order, "OUT_FOR_DELIVERY")
        transition_order(db, order, "DELIVERED")
        db.commit()

    tr = client.get(f"/api/orders/{order_id}/track", headers=headers).json()
    assert tr["status"] == "DELIVERED"
    assert [e["status"] for e in tr["status_history"]] == [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    ]
