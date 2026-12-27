"""
Regression tests A–H for strict Jain verification, ₹500 total-budget enforcement,
read-only recommendations (never mutating cart), and Gemini final-response failure handling.
"""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.database.session import SessionLocal
from app.models.entities import CartItem, Dish, Restaurant, User
from app.services import agent as agent_service
from app.services.budget_validator import (
    find_verified_budget_recommendations,
    inspect_jain_suitability,
    validate_jain_and_budget,
)
from app.services.commerce import serialize_cart


def _create_user(client, email: str, diet: str = "jain", city: str = "Bengaluru"):
    r = client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": "StrongPass@123",
            "full_name": "Jain Budget Tester",
            "city": city,
            "diet": diet,
            "allergens": [],
            "default_budget": 500,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["user"]


def test_A_jain_dishes_under_500_including_all_fees(client):
    """Test A: Verified Jain-friendly dishes under ₹500 including delivery, platform fee & tax."""
    u_info = _create_user(client, "jain-a@example.com", diet="jain", city="Bengaluru")
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        res = find_verified_budget_recommendations(
            db, user=user, max_total_inr=500, require_jain=True, city="Bengaluru", limit=5
        )
        assert res["ok"] is True
        assert res["cart_modified"] is False
        assert len(res["qualifying_options"]) > 0

        for opt in res["qualifying_options"]:
            assert opt["valid"] is True
            bill = opt["bill"]
            computed = bill["subtotal"] + bill["delivery_fee"] + bill["platform_fee"] + bill["tax"] + bill["other_mandatory_charges"]
            assert bill["total_amount"] == computed
            assert bill["total_amount"] <= 500
            assert bill["remaining_budget"] == 500 - bill["total_amount"]
            for it in opt["items"]:
                assert it["veg_type"] == "veg"
                assert it["jain_friendly"] is True
                assert it["jain_verification"]["verified_jain"] is True


def test_B_dish_450_exceeds_500_after_fees_rejected(client):
    """Test B: A ₹450 Jain-friendly dish whose fees + tax push total > ₹500 must be rejected."""
    u_info = _create_user(client, "jain-b@example.com", diet="jain", city="Bengaluru")
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        open_rest = db.query(Restaurant).filter(Restaurant.is_open.is_(True), Restaurant.city == "Bengaluru").first()
        assert open_rest is not None

        temp_dish = Dish(
            id="D9901",
            restaurant_id=open_rest.id,
            name="Test Jain Platter 450",
            veg_type="veg",
            jain_friendly=True,
            spice_level=2,
            allergens=[],
            price=450,
            prep_minutes=20,
            rating=4.5,
            is_available=True,
            category="Main Course",
            image_url="/images/dishes/veg-thali/veg-thali_01.jpg",
        )
        db.add(temp_dish)
        db.commit()
        try:
            res = validate_jain_and_budget(
                db, user=user, items=[{"dish_id": "D9901", "quantity": 1}], max_total_inr=500, require_jain=True
            )
            assert res["valid"] is False
            assert res["code"] == "BUDGET_EXCEEDED"
            # Subtotal ₹450 + tax ₹23 + platform ₹5 + delivery >= ₹29 => > ₹500
            assert res["bill"]["subtotal"] == 450
            assert res["bill"]["total_amount"] > 500
            assert res["bill"]["remaining_budget"] < 0
        finally:
            db.delete(temp_dish)
            db.commit()


def test_C_vegetarian_non_jain_dish_rejected(client):
    """Test C: Vegetarian dish with jain_friendly=False must NEVER be accepted as Jain."""
    u_info = _create_user(client, "jain-c@example.com", diet="veg", city="Bengaluru")
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        non_jain_veg = (
            db.query(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .filter(Restaurant.is_open.is_(True), Dish.veg_type == "veg", Dish.jain_friendly.is_(False))
            .first()
        )
        assert non_jain_veg is not None
        res = validate_jain_and_budget(
            db, user=user, items=[{"dish_id": non_jain_veg.id, "quantity": 1}], max_total_inr=1000, require_jain=True
        )
        assert res["valid"] is False
        assert res["code"] == "NOT_JAIN_FRIENDLY"


def test_D_missing_jain_status_excluded():
    """Test D: Dish with missing/unknown Jain suitability (jain_friendly=None) must be excluded."""
    fake_dish = SimpleNamespace(veg_type="veg", jain_friendly=None)
    verdict = inspect_jain_suitability(fake_dish)
    assert verdict["verified_jain"] is False
    assert verdict["code"] == "JAIN_STATUS_UNKNOWN"


def test_E_multiple_jain_dishes_combined_over_500_rejected(client):
    """Test E: Multiple Jain-friendly dishes whose combined bill exceeds ₹500 must be rejected."""
    u_info = _create_user(client, "jain-e@example.com", diet="jain", city="Bengaluru")
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        jain_dish = (
            db.query(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .filter(
                Restaurant.is_open.is_(True),
                Restaurant.city == "Bengaluru",
                Dish.veg_type == "veg",
                Dish.jain_friendly.is_(True),
                Dish.price >= 180,
                Dish.price <= 350,
            )
            .first()
        )
        assert jain_dish is not None
        res = validate_jain_and_budget(
            db,
            user=user,
            items=[{"dish_id": jain_dish.id, "quantity": 3}],
            max_total_inr=500,
            require_jain=True,
        )
        assert res["valid"] is False
        assert res["code"] == "BUDGET_EXCEEDED"
        assert res["bill"]["total_amount"] > 500


def test_F_no_suitable_dishes_returns_honest_empty_result(client):
    """Test F: Impossible ₹50 budget returns empty qualifying list with clear explanation."""
    u_info = _create_user(client, "jain-f@example.com", diet="jain", city="Bengaluru")
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        res = find_verified_budget_recommendations(
            db, user=user, max_total_inr=50, require_jain=True, city="Bengaluru"
        )
        assert res["ok"] is True
        assert res["total_qualifying"] == 0
        assert res["qualifying_options"] == []
        assert "No verified Jain-friendly" in res["message"]
        assert res["cart_modified"] is False


def test_G_valid_jain_recommendations_do_not_modify_cart(client):
    """Test G: Valid Jain recommendations under ₹500 return complete bill & photos without modifying cart."""
    u_info = _create_user(client, "jain-g@example.com", diet="nonveg", city="Hyderabad")
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        res = find_verified_budget_recommendations(
            db, user=user, max_total_inr=500, require_jain=True, city="Hyderabad", limit=3
        )
        assert res["total_qualifying"] > 0
        first = res["qualifying_options"][0]
        assert first["bill"]["total_amount"] <= 500
        assert first["bill"]["remaining_budget"] >= 0
        assert first["items"][0]["image_url"]
        assert first["restaurant"]["name"]
        assert first["eta_minutes"] > 0

        cart_after = serialize_cart(db, user)
        assert cart_after["item_count"] == 0
        assert cart_after["total_amount"] == 0
        assert db.query(CartItem).filter(CartItem.cart_id == cart_after["cart_id"]).count() == 0


def test_H_tool_succeeds_but_gemini_final_synthesis_fails(client, monkeypatch):
    """Test H: If tool succeeds but Gemini returns empty final text & synthesis fails, emit error (never generic completion)."""
    u_info = _create_user(client, "jain-h@example.com", diet="jain", city="Bengaluru")
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-intercepted-by-mock")
    from app.config import get_settings
    get_settings.cache_clear()

    call_counter = {"n": 0}

    def fake_stream(model, contents, config):
        call_counter["n"] += 1
        if call_counter["n"] == 1:
            # First round: model calls validate_order_budget tool
            fc = SimpleNamespace(name="validate_order_budget", args={"max_total_inr": 500, "require_jain": True})
            part = SimpleNamespace(function_call=fc, text=None)
            chunk = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))], usage_metadata=None)
            return iter([chunk])
        # All subsequent rounds return empty text (forcing final synthesis failure!)
        return iter([])

    def fake_generate(model, contents, config):
        return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[]))], usage_metadata=None)

    fake_client = MagicMock()
    fake_client.models.generate_content_stream.side_effect = fake_stream
    fake_client.models.generate_content.side_effect = fake_generate

    import google.genai as genai_mod
    monkeypatch.setattr(genai_mod, "Client", lambda api_key: fake_client)

    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        events = list(
            agent_service.run_agent_turn_events(
                db,
                user,
                "Strict ₹500 budget, Jain-friendly dishes only.",
                max_tool_rounds=1,
            )
        )

    event_names = [e["event"] for e in events]
    assert "tool_result" in event_names
    assert "error" in event_names
    assert "assistant" not in event_names
    for e in events:
        if e["event"] == "assistant":
            assert "I completed your request using Twiggy Genie tools" not in e["data"].get("text", "")
    get_settings.cache_clear()


def test_I_single_286_jain_dish_within_500_and_two_286_rejected(client):
    """Exact user scenario: one ₹286 Jain dish fits (<= ₹500 incl. charges); two ₹286 dishes (> ₹500) rejected."""
    u_info = _create_user(client, "jain-286@example.com", diet="jain", city="Bengaluru")
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == u_info["id"]).first()
        rest = db.query(Restaurant).filter(Restaurant.is_open.is_(True), Restaurant.city == "Bengaluru").first()
        assert rest is not None

        d1 = Dish(
            id="D9911", restaurant_id=rest.id, name="Medu Vada", veg_type="veg",
            jain_friendly=True, spice_level=1, allergens=[], price=286, prep_minutes=15,
            rating=4.5, is_available=True, category="Starters & Sides",
            image_url="/images/dishes/medu-vada/medu-vada_01.jpg",
        )
        d2 = Dish(
            id="D9912", restaurant_id=rest.id, name="Medu Vada (Regular)", veg_type="veg",
            jain_friendly=True, spice_level=1, allergens=[], price=286, prep_minutes=15,
            rating=4.4, is_available=True, category="Starters & Sides",
            image_url="/images/dishes/medu-vada/medu-vada_02.jpg",
        )
        d3 = Dish(
            id="D9913", restaurant_id=rest.id, name="Masala Dosa (Combo)", veg_type="veg",
            jain_friendly=False, spice_level=2, allergens=[], price=286, prep_minutes=15,
            rating=4.6, is_available=True, category="Main Course",
            image_url="/images/dishes/masala-dosa/masala-dosa_01.jpg",
        )
        db.add_all([d1, d2, d3])
        db.commit()
        try:
            one = validate_jain_and_budget(
                db, user=user, items=[{"dish_id": "D9911", "quantity": 1}], max_total_inr=500, require_jain=True
            )
            assert one["valid"] is True
            b = one["bill"]
            assert b["subtotal"] == 286
            assert b["total_amount"] == b["subtotal"] + b["delivery_fee"] + b["platform_fee"] + b["tax"] + b["other_mandatory_charges"]
            assert b["total_amount"] <= 500
            assert b["remaining_budget"] == 500 - b["total_amount"]

            two = validate_jain_and_budget(
                db, user=user, items=[{"dish_id": "D9911", "quantity": 2}], max_total_inr=500, require_jain=True
            )
            assert two["valid"] is False
            assert two["code"] == "BUDGET_EXCEEDED"
            assert two["bill"]["subtotal"] == 572
            assert two["bill"]["total_amount"] > 500

            non_jain = validate_jain_and_budget(
                db, user=user, items=[{"dish_id": "D9913", "quantity": 1}], max_total_inr=500, require_jain=True
            )
            assert non_jain["valid"] is False
            assert non_jain["code"] == "NOT_JAIN_FRIENDLY"
        finally:
            for obj in (d1, d2, d3):
                db.delete(obj)
            db.commit()


def test_J_sanitize_recommended_cards_blocks_variants_non_jain_missing_and_overbudget():
    """Verify UI recommendation cards strictly drop non-Jain, missing-Jain, over-budget, and duplicate variants."""
    raw_cards = [
        {"id": "D1", "name": "Medu Vada", "restaurant_id": "R1", "veg_type": "veg", "jain_friendly": True, "price": 286, "total_amount": 395},
        {"id": "D2", "name": "Lemon Rice (Special)", "restaurant_id": "R1", "veg_type": "veg", "jain_friendly": True, "price": 286, "total_amount": 395},
        {"id": "D3", "name": "Medu Vada (Regular)", "restaurant_id": "R1", "veg_type": "veg", "jain_friendly": True, "price": 286, "total_amount": 395},
        {"id": "D4", "name": "Masala Dosa (Combo)", "restaurant_id": "R1", "veg_type": "veg", "jain_friendly": False, "price": 286, "total_amount": 395},
        {"id": "D5", "name": "Rava Upma", "restaurant_id": "R1", "veg_type": "veg", "jain_friendly": None, "price": 200, "total_amount": 300},
        {"id": "D6", "name": "Jain Thali", "restaurant_id": "R1", "veg_type": "veg", "jain_friendly": True, "price": 450, "total_amount": 530},
    ]
    cleaned = agent_service._sanitize_recommended_cards(raw_cards, require_jain=True, strict_budget=500)
    names = [c["name"] for c in cleaned]
    assert names == ["Medu Vada", "Lemon Rice (Special)"]
