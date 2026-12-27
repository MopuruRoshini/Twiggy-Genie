"""Regression tests for cross-city delivery & MAX_DELIVERY_DISTANCE_KM=30 enforcement."""
from app.database.session import SessionLocal
from app.models.entities import Address, OrderConfirmation


def _signup_and_headers(client, email: str, city: str = "Bengaluru"):
    r = client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": "StrongPass@123",
            "full_name": "Zone Tester",
            "city": city,
            "diet": "nonveg",
            "allergens": [],
        },
    )
    assert r.status_code == 201, r.text
    token = r.json()["token"]
    return {"Authorization": f"Bearer {token}"}, r.json()["user"]


def test_cross_city_bengaluru_restaurant_hyderabad_address_rejected(client):
    """R001 (Bengaluru) + explicit Hyderabad address MUST fail with 422 OUT_OF_DELIVERY_ZONE."""
    headers, user = _signup_and_headers(client, "zone-cross@example.com", city="Hyderabad")
    hyd_addr_id = user["addresses"][0]["id"]

    # Add D0011 (Idli Sambar Combo, ₹343, R001 Bengaluru)
    add = client.post("/api/cart/items", headers=headers, json={"dish_id": "D0011", "quantity": 1})
    assert add.status_code == 200

    # Preview with explicit Hyderabad address_id MUST be rejected (no huge fee or confirmation created!)
    prev = client.post("/api/orders/preview", headers=headers, json={"address_id": hyd_addr_id})
    assert prev.status_code == 422, prev.text
    assert prev.json()["detail"]["code"] == "OUT_OF_DELIVERY_ZONE"
    assert prev.json()["detail"]["address_city"] == "Hyderabad"
    assert prev.json()["detail"]["restaurant_city"] == "Bengaluru"


def test_valid_bengaluru_address_within_30km_accepted_for_preview(client):
    """R001 (Bengaluru) + valid Bengaluru address within 30 km MUST succeed for preview."""
    headers, user = _signup_and_headers(client, "zone-valid@example.com", city="Bengaluru")
    blr_addr_id = user["addresses"][0]["id"]

    assert client.post("/api/cart/items", headers=headers, json={"dish_id": "D0011", "quantity": 1}).status_code == 200
    prev = client.post("/api/orders/preview", headers=headers, json={"address_id": blr_addr_id})
    assert prev.status_code == 200, prev.text
    body = prev.json()
    assert body["distance_km"] <= 30.0
    assert body["delivery_fee"] < 300
    assert body["total_amount"] < 700
    assert body["confirmation_id"].startswith("CFM-")


def test_same_city_distance_greater_than_30km_rejected(client):
    """Same-city address whose road distance exceeds MAX_DELIVERY_DISTANCE_KM (30 km) MUST be rejected."""
    headers, _ = _signup_and_headers(client, "zone-far@example.com", city="Bengaluru")
    # ~35 km north of R001 (13.04221, 77.61355) -> road distance ~46 km > 30 km
    far_addr = client.post(
        "/api/auth/addresses",
        headers=headers,
        json={
            "label": "Far Outskirts",
            "line1": "Devanahalli Outer Road",
            "city": "Bengaluru",
            "lat": 13.38,
            "lng": 77.72,
            "is_default": False,
        },
    )
    assert far_addr.status_code == 201, far_addr.text
    far_id = far_addr.json()["id"]

    assert client.post("/api/cart/items", headers=headers, json={"dish_id": "D0011", "quantity": 1}).status_code == 200
    prev = client.post("/api/orders/preview", headers=headers, json={"address_id": far_id})
    assert prev.status_code == 422, prev.text
    assert prev.json()["detail"]["code"] == "OUT_OF_DELIVERY_ZONE"
    assert prev.json()["detail"]["distance_km"] > 30.0


def test_approval_and_placement_independently_reject_invalid_location(client):
    """Even after preview (or even after approval), changing address out-of-zone MUST block approve AND place."""
    headers, user = _signup_and_headers(client, "zone-recheck@example.com", city="Bengaluru")
    blr_addr_id = user["addresses"][0]["id"]

    assert client.post("/api/cart/items", headers=headers, json={"dish_id": "D0011", "quantity": 1}).status_code == 200
    prev = client.post("/api/orders/preview", headers=headers, json={"address_id": blr_addr_id})
    assert prev.status_code == 200, prev.text
    cid = prev.json()["confirmation_id"]

    # 1. Simulate address changing to Hyderabad BEFORE approval -> approve MUST fail with 422
    with SessionLocal() as db:
        addr = db.query(Address).filter(Address.id == blr_addr_id).first()
        addr.city = "Hyderabad"
        addr.lat = 17.385
        addr.lng = 78.4867
        db.commit()

    bad_approve = client.post(f"/api/orders/{cid}/approve", headers=headers, json={})
    assert bad_approve.status_code == 422, bad_approve.text
    assert bad_approve.json()["detail"]["code"] == "OUT_OF_DELIVERY_ZONE"

    # 2. Restore valid city -> approve succeeds -> then move address > 30 km -> place MUST fail with 422
    with SessionLocal() as db:
        addr = db.query(Address).filter(Address.id == blr_addr_id).first()
        addr.city = "Bengaluru"
        addr.lat = 12.9716
        addr.lng = 77.5946
        db.commit()

    ok_approve = client.post(f"/api/orders/{cid}/approve", headers=headers, json={})
    assert ok_approve.status_code == 200, ok_approve.text

    with SessionLocal() as db:
        addr = db.query(Address).filter(Address.id == blr_addr_id).first()
        addr.lat = 13.38
        addr.lng = 77.72
        db.commit()

    bad_place = client.post("/api/orders", headers=headers, json={"confirmation_id": cid})
    assert bad_place.status_code == 422, bad_place.text
    assert bad_place.json()["detail"]["code"] == "OUT_OF_DELIVERY_ZONE"

    # Confirmation must NOT have been consumed
    with SessionLocal() as db:
        conf = db.query(OrderConfirmation).filter(OrderConfirmation.id == cid).first()
        assert conf.consumed_at is None
        assert conf.order_id is None
