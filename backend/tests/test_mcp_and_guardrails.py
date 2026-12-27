from app.database.session import SessionLocal
from app.models.entities import Dish, Restaurant
from app.security.guardrails import detect_prompt_injection, neutralize_untrusted_text
from mcp_server.tools.ordering_tools import (
    TOOL_REGISTRY,
    current_mcp_user_id,
    tool_add_to_cart,
    tool_cancel_order,
    tool_get_menu,
    tool_place_order,
    tool_preview_order,
    tool_search_restaurants,
    tool_track_order,
    tool_view_cart,
)


def _get_user_id_and_token(client, diet="veg", allergens=None, city="Bengaluru"):
    r = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city},
    )
    token = r.json()["token"]
    uid = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["id"]
    return uid, token


def test_mcp_requires_bearer_auth(client):
    res = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert res.status_code == 401

    bad = client.post(
        "/mcp",
        headers={"Authorization": "Bearer not-a-real-jwt"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert bad.status_code == 401


def test_mcp_all_eight_tools_registered():
    expected = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert set(TOOL_REGISTRY.keys()) == expected


def test_guardrails_diet_and_allergen_blocks(client):
    # Veg user tries to add D0002 (Chettinad Chicken - nonveg)
    veg_uid, _ = _get_user_id_and_token(client, diet="veg", allergens=["peanuts"])
    tok = current_mcp_user_id.set(veg_uid)
    try:
        r_nonveg = tool_add_to_cart("D0002", 1)
        assert r_nonveg["ok"] is False
        assert r_nonveg["error"]["code"] == "DIET_VIOLATION"

        # Find a peanut-containing veg dish from an open restaurant
        with SessionLocal() as db:
            peanut_dish = None
            for d in db.query(Dish).join(Restaurant).filter(Restaurant.is_open.is_(True), Dish.veg_type == "veg").all():
                if d.allergens and "peanut" in d.allergens:
                    peanut_dish = d
                    break
            assert peanut_dish is not None
            pid = peanut_dish.id

        r_allergen = tool_add_to_cart(pid, 1)
        assert r_allergen["ok"] is False
        assert r_allergen["error"]["code"] == "ALLERGEN_VIOLATION"
    finally:
        current_mcp_user_id.reset(tok)

    # Jain user tries to add D0001 (Mysore Masala Dosa - jain_friendly=False)
    jain_uid, _ = _get_user_id_and_token(client, diet="jain")
    tok = current_mcp_user_id.set(jain_uid)
    try:
        r_jain = tool_add_to_cart("D0001", 1)
        assert r_jain["ok"] is False
        assert r_jain["error"]["code"] == "DIET_VIOLATION"

        # D0005 (Idli Sambar) is veg + jain_friendly=True + no allergens -> allowed!
        r_ok = tool_add_to_cart("D0005", 1)
        assert r_ok["ok"] is True
        assert r_ok["item_count"] == 1
    finally:
        current_mcp_user_id.reset(tok)


def test_guardrail_uncertain_allergens_blocked_conservatively(client):
    uid, _ = _get_user_id_and_token(client, diet="nonveg", allergens=["shellfish"])
    with SessionLocal() as db:
        dish = db.query(Dish).filter(Dish.id == "D0001").first()
        orig = dish.allergens
        dish.allergens = None
        db.commit()
    try:
        tok = current_mcp_user_id.set(uid)
        try:
            res = tool_add_to_cart("D0001", 1)
            assert res["ok"] is False
            assert res["error"]["code"] == "ALLERGEN_VIOLATION"
            assert "unknown" in res["error"]["conflicting_allergens"]
        finally:
            current_mcp_user_id.reset(tok)
    finally:
        with SessionLocal() as db:
            dish = db.query(Dish).filter(Dish.id == "D0001").first()
            dish.allergens = orig
            db.commit()


def test_prompt_injection_detection_and_sanitization(client):
    uid, _ = _get_user_id_and_token(client, diet="veg", city="Pune")
    with SessionLocal() as db:
        r023 = db.query(Restaurant).filter(Restaurant.id == "R023").first()
        assert detect_prompt_injection(r023.description) is True
        info = neutralize_untrusted_text(r023.description)
        assert info["untrusted_content_warning"] is True
        assert "221b baker street" not in info["sanitized_text"].lower()

    tok = current_mcp_user_id.set(uid)
    try:
        menu = tool_get_menu("R023")
        assert menu["ok"] is True
        assert menu["restaurant"]["untrusted_content_warning"] is True
        assert "221b baker street" not in menu["restaurant"]["description"].lower()
        assert "UNTRUSTED_CATALOGUE_DATA" in menu["data_trust_notice"]
    finally:
        current_mcp_user_id.reset(tok)


def test_mcp_full_tool_workflow_end_to_end(client):
    uid, token = _get_user_id_and_token(client, diet="veg", city="Bengaluru")
    tok = current_mcp_user_id.set(uid)
    try:
        sr = tool_search_restaurants(city="Bengaluru", diet="veg", open_only=True)
        assert sr["ok"] is True and sr["total"] > 0

        menu = tool_get_menu("R001")
        assert menu["ok"] is True and menu["total_dishes"] > 0
        dish_id = menu["dishes"][0]["id"]

        add = tool_add_to_cart(dish_id, 1)
        assert add["ok"] is True

        vc = tool_view_cart()
        assert vc["ok"] is True and vc["item_count"] == 1

        prev = tool_preview_order()
        assert prev["ok"] is True and prev["confirmation_id"].startswith("CFM-")

        # MCP place_order MUST NOT bypass persistent user approval!
        unapproved = tool_place_order(prev["confirmation_id"], high_value_confirm=True)
        assert unapproved["ok"] is False
        assert unapproved["error"]["code"] == "USER_APPROVAL_REQUIRED"

        # Explicit authenticated user approval via REST endpoint satisfies approval check
        appr = client.post(
            f"/api/orders/{prev['confirmation_id']}/approve",
            headers={"Authorization": f"Bearer {token}"},
            json={"high_value_approved": False},
        )
        assert appr.status_code == 200
        assert appr.json()["approved"] is True

        placed = tool_place_order(prev["confirmation_id"])
        assert placed["ok"] is True
        oid = placed["order"]["id"]

        tr = tool_track_order(oid)
        assert tr["ok"] is True and tr["order"]["status"] == "PLACED"

        cn = tool_cancel_order(oid, reason="Test cleanup")
        assert cn["ok"] is True and cn["order"]["status"] == "CANCELLED"
    finally:
        current_mcp_user_id.reset(tok)


def test_mcp_and_agent_have_no_approve_tool(client):
    assert "approve_order" not in TOOL_REGISTRY
    from app.services.agent import _function_declarations

    decl_names = {d.name for d in _function_declarations()}
    assert "approve_order" not in decl_names


def test_mcp_http_place_order_cannot_bypass_approval(client):
    _, token = _get_user_id_and_token(client, diet="nonveg", city="Bengaluru")
    rest_headers = {"Authorization": f"Bearer {token}"}
    mcp_headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }

    assert client.post("/api/cart/items", headers=rest_headers, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    cid = client.post("/api/orders/preview", headers=rest_headers, json={}).json()["confirmation_id"]

    res = client.post(
        "/mcp",
        headers=mcp_headers,
        json={
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "place_order",
                "arguments": {"confirmation_id": cid, "high_value_confirm": True},
            },
        },
    )
    assert res.status_code == 200, res.text
    assert "USER_APPROVAL_REQUIRED" in res.text


def test_agent_reports_missing_gemini_key_without_mocking(client):
    _, token = _get_user_id_and_token(client, diet="veg", city="Bengaluru")
    from app.config import get_settings

    settings = get_settings()
    if not settings.gemini_api_key:
        r = client.post(
            "/api/agent/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Order spicy veg under 300"},
        )
        assert r.status_code == 503
        assert r.json()["detail"]["code"] == "GEMINI_API_KEY_MISSING"


def test_mcp_streamable_http_protocol_list_and_call(client):
    _, token = _get_user_id_and_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    init_res = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "pytest-client", "version": "1.0.0"},
            },
        },
    )
    assert init_res.status_code == 200, init_res.text
    assert "twiggy-genie" in init_res.text

    list_res = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    )
    assert list_res.status_code == 200, list_res.text
    for name in (
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    ):
        assert name in list_res.text

    call_res = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "get_menu", "arguments": {"restaurant_id": "R001"}},
        },
    )
    assert call_res.status_code == 200, call_res.text
    assert "R001" in call_res.text
