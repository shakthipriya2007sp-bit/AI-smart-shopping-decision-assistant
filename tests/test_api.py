"""Integration tests for all HTML routes, all 7 API endpoints, error contract, and history."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize("path", ["/", "/compare", "/recommendation", "/chat", "/history"])
def test_page_routes_render_ok(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert b"Sample data, not live prices" in resp.data
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"


def test_get_products_search_filter_and_empty(client):
    """TC-01, TC-02, TC-03."""
    resp = client.get("/api/products")
    assert resp.status_code == 200
    all_products = resp.get_json()["products"]
    assert len(all_products) == 44
    assert all(p["is_sample"] is True for p in all_products)

    # category=all returns full catalogue
    resp_all = client.get("/api/products?category=all")
    assert resp_all.status_code == 200
    assert len(resp_all.get_json()["products"]) == 44

    # New categories return seeded products
    for cat in ("electronics", "home_appliances", "fashion", "accessories"):
        resp_cat = client.get(f"/api/products?category={cat}")
        assert resp_cat.status_code == 200
        items = resp_cat.get_json()["products"]
        assert len(items) >= 5
        assert all(p["category"] == cat for p in items)

    # Mixed-case partial name search
    resp = client.get("/api/products?q=nOvA")
    assert resp.status_code == 200
    names = [p["name"] for p in resp.get_json()["products"]]
    assert "Nova One 5G" in names

    # Category + max_price
    resp = client.get("/api/products?category=phones&max_price=20000")
    assert resp.status_code == 200
    phones = resp.get_json()["products"]
    assert len(phones) > 0
    assert all(p["category"] == "phones" and p["price"] <= 20000 for p in phones)

    # Non-existent name
    resp = client.get("/api/products?q=doesnotexistxyz")
    assert resp.status_code == 200
    assert resp.get_json()["products"] == []


def test_get_product_by_id_and_404(client):
    resp = client.get("/api/products/1")
    assert resp.status_code == 200
    prod = resp.get_json()["product"]
    assert prod["name"] == "Apex Lite 5G"
    assert "specs" in prod and "pros" in prod and "cons" in prod

    resp_404 = client.get("/api/products/9999")
    assert resp_404.status_code == 404
    err = resp_404.get_json()["error"]
    assert err["code"] == "not_found"


def test_api_compare_valid_and_invalid(client):
    """TC-05, TC-06, TC-07."""
    # Valid comparison of 3 phones (IDs 1, 2, 3)
    resp = client.post(
        "/api/compare",
        json={
            "ids": [1, 2, 3],
            "budget": 30000,
            "preferences": ["5G", "AMOLED display", "Optical stabilisation"],
            "weights": {"affordability": 3, "rating": 3, "features": 3, "preference": 3},
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["best_id"] == 2
    assert len(data["products"]) == 3
    assert len(data["price_differences"]) == 3

    # Verify exact worked example scores in seeded DB!
    by_id = {p["id"]: p for p in data["products"]}
    assert by_id[1]["score"] == 74.1
    assert by_id[2]["score"] == 84.5

    # Valid comparison of 4 phones (no 3-item cap; up to 4 per SRS FR-13)
    resp4 = client.post(
        "/api/compare",
        json={"ids": [1, 2, 3, 4], "budget": 30000},
    )
    assert resp4.status_code == 200
    assert len(resp4.get_json()["products"]) == 4

    # TC-05: Fifth product rejected
    resp_5 = client.post("/api/compare", json={"ids": [1, 2, 3, 4, 5]})
    assert resp_5.status_code == 400
    assert resp_5.get_json()["error"]["code"] == "invalid_input"

    # TC-06: Mixed categories rejected (phone id 1 + laptop id 9)
    resp_mix = client.post("/api/compare", json={"ids": [1, 9]})
    assert resp_mix.status_code == 400
    assert "same category" in resp_mix.get_json()["error"]["message"].lower()


def test_api_recommend_valid_and_nothing_in_budget(client):
    """TC-04, TC-09, TC-12."""
    # Invalid budget 0 rejected
    resp_zero = client.post("/api/recommend", json={"category": "phones", "budget": 0})
    assert resp_zero.status_code == 400
    assert resp_zero.get_json()["error"]["field"] == "budget"

    # Negative budget rejected
    resp_neg = client.post("/api/recommend", json={"category": "phones", "budget": -500})
    assert resp_neg.status_code == 400

    # Normal recommendation
    resp = client.post(
        "/api/recommend",
        json={
            "category": "phones",
            "budget": 30000,
            "preferences": ["5G", "AMOLED display", "Optical stabilisation"],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["best"]["name"] == "Nova One 5G"
    assert data["best"]["score"] == 84.5
    assert len(data["alternatives"]) == 2
    assert data["closest"] is None

    # Budget below every phone -> closest option returned
    resp_low = client.post("/api/recommend", json={"category": "phones", "budget": 5000})
    assert resp_low.status_code == 200
    low_data = resp_low.get_json()
    assert low_data["best"] is None
    assert low_data["closest"]["product"]["name"] == "Breeze Mini"
    assert low_data["closest"]["extra_needed"] == 11499 - 5000


def test_api_chat_and_history_lifecycle(client):
    """TC-17, TC-18, TC-19."""
    # Chat recommendation should save to history
    chat_resp = client.post(
        "/api/chat",
        json={"message": "Best phone under 25k?", "context": {"category": "phones"}},
    )
    assert chat_resp.status_code == 200
    c_data = chat_resp.get_json()
    assert c_data["product_ids"]
    assert len(c_data["suggestions"]) >= 1

    # Comparison should save newer entry to history
    client.post("/api/compare", json={"ids": [1, 2], "budget": 30000})

    hist_resp = client.get("/api/history")
    assert hist_resp.status_code == 200
    items = hist_resp.get_json()["items"]
    assert len(items) == 2
    # Newest first
    assert items[0]["type"] == "comparison"
    assert items[1]["type"] == "recommendation"

    # Script tag input in search & chat treated as safe text (no server execution/error)
    xss_search = client.get("/api/products?q=<script>alert(1)</script>")
    assert xss_search.status_code == 200
    assert xss_search.get_json()["products"] == []

    xss_chat = client.post("/api/chat", json={"message": "<script>alert(1)</script>"})
    assert xss_chat.status_code == 200

    # Delete history
    del_resp = client.delete("/api/history")
    assert del_resp.status_code == 200
    assert del_resp.get_json()["deleted"] == 2

    empty_hist = client.get("/api/history")
    assert empty_hist.get_json()["items"] == []


def test_request_size_limit_413(client):
    big_payload = '{"message": "' + ("x" * 70_000) + '"}'
    resp = client.post("/api/chat", data=big_payload, content_type="application/json")
    assert resp.status_code == 413
    assert resp.get_json()["error"]["code"] == "too_large"
