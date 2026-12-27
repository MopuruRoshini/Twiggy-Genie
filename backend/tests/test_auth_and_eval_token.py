def test_eval_token_exact_contract(client):
    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert list(body.keys()) == ["token"]
    token = body["token"]
    assert isinstance(token, str) and len(token) > 20

    # Verify token maps to a fresh user with normalized allergens ("peanuts" -> "peanut")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    user = me.json()
    assert user["is_eval_user"] is True
    assert user["profile"]["diet"] == "veg"
    assert user["profile"]["allergens"] == ["peanut"]
    assert user["profile"]["city"] == "Bengaluru"
    assert user["profile"]["default_budget"] == 500


def test_eval_token_supported_diets_and_validation(client):
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        r = client.post("/api/eval/token", json={"diet": diet, "allergens": [], "city": "Mumbai"})
        assert r.status_code == 200
        assert "token" in r.json()

    bad = client.post("/api/eval/token", json={"diet": "keto_invalid", "allergens": [], "city": "Delhi"})
    assert bad.status_code == 422


def test_signup_login_profile_and_address_flow(client):
    email = "ananya.test@example.com"
    signup = client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": "Ananya Rao",
            "city": "Bengaluru",
            "diet": "jain",
            "allergens": ["dairy", "peanuts"],
            "default_budget": 450,
        },
    )
    assert signup.status_code == 201
    token = signup.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/signup",
        json={"email": email, "password": "StrongPassword!123", "full_name": "Ananya Dup"},
    )
    assert dup.status_code == 409

    # Login succeeds with right password, fails with wrong
    bad_login = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert bad_login.status_code == 401
    good_login = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword!123"})
    assert good_login.status_code == 200

    # Profile update
    upd = client.put(
        "/api/auth/profile",
        headers=headers,
        json={"city": "Pune", "default_budget": 600},
    )
    assert upd.status_code == 200
    assert upd.json()["profile"]["city"] == "Pune"
    assert upd.json()["profile"]["default_budget"] == 600

    # Add address
    addr = client.post(
        "/api/auth/addresses",
        headers=headers,
        json={"label": "Work", "line1": "Baner Road 42", "city": "Pune", "is_default": True},
    )
    assert addr.status_code == 201
    assert addr.json()["label"] == "Work"
    assert addr.json()["is_default"] is True

    # Unauthorized request rejected
    assert client.get("/api/auth/me").status_code == 401
