"""Defensive security & bug-regression tests for SmartCart AI."""

from __future__ import annotations

import pytest

from app.chatbot import detect_category, respond_to_message
from app.config import Config
from data.seed import SAMPLE_PRODUCTS


def _seeded_list():
    return [dict(p, id=idx + 1) for idx, p in enumerate(SAMPLE_PRODUCTS)]


def test_security_headers_present_on_pages_and_api(client):
    for path in ["/", "/compare", "/api/products", "/api/dashboard"]:
        resp = client.get(path)
        assert resp.status_code == 200
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
        assert "camera=()" in resp.headers.get("Permissions-Policy", "")
        csp = resp.headers.get("Content-Security-Policy", "")
        assert "default-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp


def test_debug_off_and_no_hardcoded_secret_key(app):
    assert app.config["DEBUG"] is False
    assert Config.SECRET_KEY != "smartcart-local-dev-key-change-in-prod"
    assert len(Config.SECRET_KEY) >= 32


def test_favicon_returns_204(client):
    resp = client.get("/favicon.ico")
    assert resp.status_code == 204


def test_sql_like_wildcards_escaped(client):
    """Searching '%' or '_' must match literally, not dump the whole catalog."""
    r_pct = client.get("/api/products?q=%25")
    assert r_pct.status_code == 200
    assert r_pct.get_json()["products"] == []

    r_under = client.get("/api/products?q=____")
    assert r_under.status_code == 200
    assert r_under.get_json()["products"] == []

    r_sugg = client.get("/api/products/suggest?q=%25")
    assert r_sugg.status_code == 200
    assert r_sugg.get_json()["suggestions"] == []


@pytest.mark.parametrize(
    "payload",
    [
        {"q": "' UNION SELECT 1,2,3,4,5,6,7,8,9,10,11 --"},
        {"category": "phones' OR '1'='1"},
        {"brand": "'; DROP TABLE products; --"},
        {"sort": "price; DROP TABLE products; --"},
        {"max_price": "1000 OR 1=1"},
        {"min_price": "-5"},
    ],
)
def test_sqli_and_parameter_tampering_safe(client, payload):
    resp = client.get("/api/products", query_string=payload)
    # Must either return safely filtered 200 or structured 400 validation error — never 500.
    assert resp.status_code in (200, 400)
    if resp.status_code == 400:
        assert "error" in resp.get_json()
    # Table must still be intact.
    assert len(client.get("/api/products").get_json()["products"]) >= 44


@pytest.mark.parametrize(
    "bad_url",
    [
        "https://user:pass@example.com/img.png",
        "https://.",
        "https://..",
        "https://example.com./img.png",
        "https://localhost-bad",
        "vbscript:msgbox(1)",
        "http://example.com/a\nb",
    ],
)
def test_hardened_url_validation(client, bad_url):
    resp = client.post(
        "/api/products",
        json={
            "name": "URL Hardening Test",
            "category": "phones",
            "brand": "Test",
            "price": 12000,
            "image_url": bad_url,
        },
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["field"] == "image_url"


def test_specs_rejects_boolean_values(client):
    resp = client.post(
        "/api/products",
        json={
            "name": "Bool Spec Test",
            "category": "phones",
            "brand": "Test",
            "price": 12000,
            "specs": {"Waterproof": True},
        },
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["field"] == "specs"


def test_malformed_json_and_wrong_content_type_handled_cleanly(client):
    r1 = client.post("/api/compare", data="{not valid json", content_type="application/json")
    assert r1.status_code == 400
    assert r1.get_json()["error"]["code"] == "invalid_input"

    r2 = client.post("/api/chat", data="message=hello", content_type="application/x-www-form-urlencoded")
    assert r2.status_code == 400
    assert r2.get_json()["error"]["code"] == "invalid_input"

    r3 = client.post("/api/recommend", json=[1, 2, 3])
    assert r3.status_code == 400

    # Method not allowed returns structured JSON
    r4 = client.delete("/api/products")
    assert r4.status_code == 405
    assert "error" in r4.get_json()


def test_path_traversal_and_invalid_ids_safe(client):
    for bad in ["../../etc/passwd", "abc", "-1", "0", "1;DROP"]:
        resp = client.get(f"/api/products/{bad}")
        assert resp.status_code in (400, 404)


def test_chatbot_multiword_category_and_grammar():
    assert detect_category("best smart tv under 40k") == "electronics"
    assert detect_category("recommend an air purifier under 15k") == "home_appliances"
    assert detect_category("best mechanical keyboard under 5k") == "accessories"

    res_phone = respond_to_message("Best phone?", {}, _seeded_list())
    assert "smartphones (phones)" in res_phone["reply"]
    assert "Best phone under 25k?" in res_phone["suggestions"]

    res_after = respond_to_message("Best phone under 25k?", {}, _seeded_list())
    assert "Which phones has" not in " ".join(res_after["suggestions"])
    assert "Which phone has more features?" in res_after["suggestions"]

    res_hp = respond_to_message("Best headphones?", {}, _seeded_list())
    assert "Which headphones give better value?" in res_hp["suggestions"]


def test_no_duplicate_quick_compare_listener_in_compare_remove_handler():
    """Regression test: remove handler on /compare must not re-bind .quick-compare-btn listeners."""
    from pathlib import Path

    ui_js = Path(__file__).resolve().parent.parent / "app" / "static" / "js" / "ui.js"
    src = ui_js.read_text(encoding="utf-8")
    assert src.count("querySelectorAll('.quick-compare-btn')") == 1
    assert "return cid !== p.id;" in src


def test_empty_db_never_returns_500_across_all_routes(tmp_path):
    """Regression test: every page & API endpoint must return clean 2xx/4xx on an empty DB (no 500)."""
    from app import create_app

    empty_app = create_app(
        {
            "TESTING": True,
            "DEBUG": False,
            "DATABASE_PATH": str(tmp_path / "empty.db"),
        }
    )
    c = empty_app.test_client()

    calls = [
        ("GET", "/", None),
        ("GET", "/dashboard", None),
        ("GET", "/compare", None),
        ("GET", "/recommendation", None),
        ("GET", "/wishlist", None),
        ("GET", "/manage-products", None),
        ("GET", "/chat", None),
        ("GET", "/history", None),
        ("GET", "/favicon.ico", None),
        ("GET", "/api/products", None),
        ("GET", "/api/products/brands", None),
        ("GET", "/api/products/suggest?q=phone", None),
        ("GET", "/api/products/recommend-query?q=phone+under+25k", None),
        ("GET", "/api/products/1", None),
        ("GET", "/api/wishlist", None),
        ("GET", "/api/dashboard", None),
        ("GET", "/api/history", None),
        ("POST", "/api/compare", {"ids": [1, 2], "budget": 30000}),
        ("POST", "/api/recommend", {"category": "phones", "budget": 30000}),
        ("POST", "/api/chat", {"message": "Best phone under 25k?"}),
        ("POST", "/api/chat", {"message": "Which phone gives better value?"}),
        ("POST", "/api/chat", {"message": "Is the costly phone worth it?"}),
        ("POST", "/api/chat", {"message": "Which phone has more features?"}),
        ("DELETE", "/api/history", None),
        ("DELETE", "/api/wishlist/1", None),
        ("DELETE", "/api/products/1", None),
        ("PUT", "/api/products/1", {"price": 100}),
    ]
    for method, url, body in calls:
        resp = getattr(c, method.lower())(url, json=body) if body is not None else getattr(c, method.lower())(url)
        assert resp.status_code < 500, f"{method} {url} crashed with {resp.status_code}: {resp.data!r}"


def test_inline_svg_favicon_present(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b'rel="icon" type="image/svg+xml"' in resp.data


def test_update_custom_product_category_sanitizes_stale_features(client):
    """Changing a custom product's category without passing features must drop invalid old features."""
    create_resp = client.post(
        "/api/products",
        json={
            "name": "Category Switch Device",
            "category": "phones",
            "brand": "SwitchCo",
            "price": 22000,
            "rating": 4.3,
            "features": ["5G", "AMOLED display", "Fast charging"],
        },
    )
    assert create_resp.status_code == 201
    pid = create_resp.get_json()["product"]["id"]

    upd_resp = client.put(f"/api/products/{pid}", json={"category": "laptops"})
    assert upd_resp.status_code == 200
    updated = upd_resp.get_json()["product"]
    assert updated["category"] == "laptops"
    assert "5G" not in updated["features"]
    assert "AMOLED display" not in updated["features"]
    assert "Fast charging" not in updated["features"]

    # Clean up
    assert client.delete(f"/api/products/{pid}").status_code == 200


def test_recommendation_effective_weights_match_breakdown_js():
    """Regression test: /recommendation passes backend breakdown flags to effectiveWeightPercentages."""
    from pathlib import Path

    ui_js = Path(__file__).resolve().parent.parent / "app" / "static" / "js" / "ui.js"
    src = ui_js.read_text(encoding="utf-8")
    assert "function effectiveWeightPercentages(hasBudgetOverride, hasPrefsOverride)" in src
    assert "bd.affordability !== null && bd.affordability !== undefined" in src
    assert "bd.preference !== null && bd.preference !== undefined" in src


def test_self_contained_css_svg_icons_and_strict_csp(client):
    """Verify strict CSP (no unsafe-inline scripts), SVG icons, and static asset MIME types."""
    resp = client.get("/")
    assert resp.status_code == 200
    csp = resp.headers.get("Content-Security-Policy", "")
    assert "script-src 'self';" in csp
    assert "unsafe-inline" not in csp.split("style-src")[0]
    assert b"cdn.tailwindcss.com" not in resp.data
    assert b"<svg class=\"sc-icon" in resp.data

    css_resp = client.get("/static/css/style.css")
    assert css_resp.status_code == 200
    assert "text/css" in css_resp.content_type

    js_resp = client.get("/static/js/ui.js")
    assert js_resp.status_code == 200
    assert "javascript" in js_resp.content_type


def test_all_js_and_template_svg_icons_defined():
    """Ensure every icon referenced in templates or ui.js has a matching SVG definition."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    icons_tpl = (root / "app" / "templates" / "_icons.html").read_text(encoding="utf-8")
    ui_js = (root / "app" / "static" / "js" / "ui.js").read_text(encoding="utf-8")

    defined_tpl_icons = set(re.findall(r"'([a-z0-9_]+)':\s*'<", icons_tpl))
    used_tpl_icons = set()
    for p in (root / "app" / "templates").glob("*.html"):
        if p.name == "_icons.html":
            continue
        txt = p.read_text(encoding="utf-8")
        used_tpl_icons.update(re.findall(r"icon\('([a-z0-9_]+)'", txt))
        # Also include nav_items tuple icon names in base.html
        if p.name == "base.html":
            used_tpl_icons.update(re.findall(r"\('(?:home|dashboard|compare|recommendation|wishlist|manage|chat|history)',\s*'[^']+',\s*'([a-z0-9_]+)'", txt))
    assert used_tpl_icons.issubset(defined_tpl_icons), f"Missing template icons: {used_tpl_icons - defined_tpl_icons}"

    defined_js_icons = set(re.findall(r"^\s*([a-z0-9_]+):\s*\[\{", ui_js, flags=re.M))
    used_js_icons = set(re.findall(r"makeIcon\((?:[^)]*?\?\s*'([a-z0-9_]+)'\s*:\s*'([a-z0-9_]+)'|'([a-z0-9_]+)')", ui_js))
    flat_used_js = {item for tup in used_js_icons for item in tup if item}
    assert flat_used_js.issubset(defined_js_icons), f"Missing JS icons: {flat_used_js - defined_js_icons}"
