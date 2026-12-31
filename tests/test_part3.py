"""Part 3 tests: DB migration, custom product CRUD, advanced search/filters/sort, wishlist, dashboard, and security."""

from __future__ import annotations

import json
import sqlite3

import pytest

from app import create_app
from app.database import migrate_db
from data.seed import seed_database


@pytest.mark.parametrize("path", ["/dashboard", "/wishlist", "/manage-products"])
def test_part3_pages_render_ok(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"


def test_non_destructive_migration_preserves_existing_records(tmp_path):
    """Upgrading a legacy Part 2 DB must keep all existing products and history rows intact."""
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            brand TEXT NOT NULL,
            price INTEGER NOT NULL,
            rating REAL NOT NULL,
            features TEXT NOT NULL,
            specs TEXT NOT NULL,
            pros TEXT NOT NULL,
            cons TEXT NOT NULL,
            is_sample INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            summary TEXT NOT NULL,
            product_ids TEXT NOT NULL,
            request TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    conn.execute(
        "INSERT INTO products (name, category, brand, price, rating, features, specs, pros, cons, is_sample) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
        ("Legacy Phone", "phones", "Legacy", 15000, 4.2, "[]", "{}", "[]", "[]"),
    )
    conn.execute(
        "INSERT INTO history (type, summary, product_ids, request, created_at) VALUES (?, ?, ?, ?, ?)",
        ("comparison", "Old comparison", "[1]", "{}", "2026-01-01T00:00:00+00:00"),
    )
    conn.commit()

    migrate_db(conn)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(products)").fetchall()}
    assert {"description", "image_url", "product_link", "created_at"}.issubset(cols)
    assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM history").fetchone()[0] == 1
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "wishlist" in tables
    conn.close()


def test_custom_product_crud_and_sample_protection(client):
    # Create custom product
    create_resp = client.post(
        "/api/products",
        json={
            "name": "My Custom Phone X",
            "category": "phones",
            "brand": "CustomCo",
            "price": 18500,
            "rating": 4.5,
            "description": "Manually added everyday phone.",
            "image_url": "https://example.com/phone-x.jpg",
            "product_link": "https://example.com/buy/phone-x",
            "features": ["5G", "Fast charging"],
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.get_json()["product"]
    assert created["is_sample"] is False
    assert created["description"] == "Manually added everyday phone."
    cid = created["id"]

    # Duplicate name rejected (case-insensitive)
    dup_resp = client.post(
        "/api/products",
        json={
            "name": "my custom phone x",
            "category": "phones",
            "brand": "CustomCo",
            "price": 19000,
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.get_json()["error"]["code"] == "duplicate"

    # Update custom product
    upd_resp = client.put(
        f"/api/products/{cid}",
        json={"price": 17999, "description": "Updated description."},
    )
    assert upd_resp.status_code == 200
    updated = upd_resp.get_json()["product"]
    assert updated["price"] == 17999
    assert updated["description"] == "Updated description."
    assert updated["is_sample"] is False

    # Search includes both sample and custom products
    search_resp = client.get("/api/products?q=CustomCo")
    assert search_resp.status_code == 200
    assert any(p["id"] == cid for p in search_resp.get_json()["products"])

    # Cannot edit or delete sample product (id=1)
    assert client.put("/api/products/1", json={"price": 999}).status_code == 403
    del_sample = client.delete("/api/products/1")
    assert del_sample.status_code == 403
    assert del_sample.get_json()["error"]["code"] == "forbidden"

    # Add custom product to wishlist then delete product -> cascades cleanly
    assert client.post("/api/wishlist", json={"product_id": cid}).status_code == 201
    del_custom = client.delete(f"/api/products/{cid}")
    assert del_custom.status_code == 200
    assert client.get("/api/products/{}".format(cid)).status_code == 404
    assert cid not in client.get("/api/wishlist").get_json()["ids"]


@pytest.mark.parametrize(
    "bad_url",
    [
        "javascript:alert(1)",
        "JAVASCRIPT:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
        "//evil.example.com/img.png",
        "not a valid url",
    ],
)
def test_dangerous_urls_rejected_for_image_and_link(client, bad_url):
    r1 = client.post(
        "/api/products",
        json={
            "name": "BadImgTest",
            "category": "phones",
            "brand": "Test",
            "price": 10000,
            "image_url": bad_url,
        },
    )
    assert r1.status_code == 400
    assert r1.get_json()["error"]["field"] == "image_url"

    r2 = client.post(
        "/api/products",
        json={
            "name": "BadLinkTest",
            "category": "phones",
            "brand": "Test",
            "price": 10000,
            "product_link": bad_url,
        },
    )
    assert r2.status_code == 400
    assert r2.get_json()["error"]["field"] == "product_link"


def test_advanced_search_filters_sorting_and_suggestions(client):
    # Brand filter + list
    brands_resp = client.get("/api/products/brands?category=phones")
    assert brands_resp.status_code == 200
    assert "NovaTech" in brands_resp.get_json()["brands"]

    by_brand = client.get("/api/products?brand=NovaTech")
    assert by_brand.status_code == 200
    assert len(by_brand.get_json()["products"]) >= 1
    assert all(p["brand"] == "NovaTech" for p in by_brand.get_json()["products"])

    # Price range
    ranged = client.get("/api/products?min_price=15000&max_price=30000&sort=price_asc")
    assert ranged.status_code == 200
    items = ranged.get_json()["products"]
    assert len(items) > 0
    prices = [p["price"] for p in items]
    assert prices == sorted(prices)
    assert all(15000 <= pr <= 30000 for pr in prices)

    # Descending price sort & name sort
    desc = [p["price"] for p in client.get("/api/products?category=phones&sort=price_desc").get_json()["products"]]
    assert desc == sorted(desc, reverse=True)
    names = [p["name"].lower() for p in client.get("/api/products?category=phones&sort=name_asc").get_json()["products"]]
    assert names == sorted(names)

    # Invalid range & sort rejected
    assert client.get("/api/products?min_price=50000&max_price=10000").status_code == 400
    assert client.get("/api/products?sort=hax").status_code == 400

    # Suggestions
    sugg = client.get("/api/products/suggest?q=nova")
    assert sugg.status_code == 200
    assert any("Nova" in s["name"] for s in sugg.get_json()["suggestions"])

    # SQL injection payload handled safely via parameterized queries
    sqli = client.get("/api/products?q=' OR 1=1 --&brand=' OR '1'='1")
    assert sqli.status_code == 200
    assert sqli.get_json()["products"] == []


def test_query_based_smart_recommendation(client):
    resp = client.get("/api/products/recommend-query?q=phone+under+25k")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["budget_used"] == 25000.0
    assert data["best_value"] is not None
    assert data["match_count"] >= 0


def test_wishlist_lifecycle_and_dashboard_stats(client):
    # Initially empty
    w0 = client.get("/api/wishlist").get_json()
    assert w0["count"] == 0

    # Add product 1 & 2 (and test idempotency on duplicate add)
    assert client.post("/api/wishlist", json={"product_id": 1}).status_code == 201
    assert client.post("/api/wishlist", json={"product_id": 1}).status_code == 201
    assert client.post("/api/wishlist", json={"product_id": 2}).status_code == 201
    w1 = client.get("/api/wishlist").get_json()
    assert w1["count"] == 2
    assert set(w1["ids"]) == {1, 2}

    # Unknown product rejected
    assert client.post("/api/wishlist", json={"product_id": 99999}).status_code == 404

    # Dashboard reflects live counts
    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    d = dash.get_json()
    assert d["total_products"] == 44
    assert d["sample_products"] == 44
    assert d["custom_products"] == 0
    assert d["wishlist_count"] == 2
    assert d["best_value"] is not None
    assert d["top_rated"] is not None
    assert len(d["categories"]) == 7

    # Remove product 1
    assert client.delete("/api/wishlist/1").status_code == 200
    assert client.get("/api/wishlist").get_json()["count"] == 1
    assert client.delete("/api/wishlist/1").status_code == 404


def test_xss_content_stored_and_returned_as_data(client):
    xss_name = "<script>alert('xss')</script> Safe Item"
    resp = client.post(
        "/api/products",
        json={
            "name": xss_name,
            "category": "accessories",
            "brand": "<b>Brand</b>",
            "price": 1999,
            "description": "<img src=x onerror=alert(1)>",
        },
    )
    assert resp.status_code == 201
    created = resp.get_json()["product"]
    # JSON keeps raw text; UI renders strictly via textContent (never innerHTML).
    assert created["name"] == xss_name
    assert client.get("/manage-products").status_code == 200
    # Cleanup
    assert client.delete(f"/api/products/{created['id']}").status_code == 200
