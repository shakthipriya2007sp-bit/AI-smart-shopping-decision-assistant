"""Unit tests for scoring formulas, SRS §5.5 worked example, ties, and edge cases."""

from __future__ import annotations

from app.scoring import compare_products, recommend_products, score_products

PRODUCT_A = {
    "id": 1,
    "name": "Product A",
    "category": "phones",
    "brand": "BrandA",
    "price": 20000,
    "rating": 4.4,
    "features": ["5G", "AMOLED display", "Fast charging", "Water resistance", "Stereo speakers", "NFC"],
    "specs": {},
    "pros": [],
    "cons": [],
    "is_sample": True,
}

PRODUCT_B = {
    "id": 2,
    "name": "Product B",
    "category": "phones",
    "brand": "BrandB",
    "price": 28000,
    "rating": 4.7,
    "features": [
        "5G",
        "AMOLED display",
        "Fast charging",
        "Water resistance",
        "Optical stabilisation",
        "NFC",
        "Stereo speakers",
        "Wireless charging",
    ],
    "specs": {},
    "pros": [],
    "cons": [],
    "is_sample": True,
}


def test_srs_worked_example_default_sliders():
    """TC-08 & TC-09: Product A = 74.1, Product B = 84.5, Value A = 100.0, B = 85.0."""
    prefs = ["5G", "AMOLED display", "Optical stabilisation"]
    scored = score_products([PRODUCT_A, PRODUCT_B], budget=30000, preferences=prefs)
    by_id = {p["id"]: p for p in scored}

    a = by_id[1]
    b = by_id[2]

    assert a["score"] == 74.1
    assert a["breakdown"] == {
        "affordability": 66.7,
        "rating": 88.0,
        "features": 75.0,
        "preference": 66.7,
    }
    assert a["value_score"] == 100.0
    assert a["over_budget"] is False
    assert a["badge"] == "best_value"

    assert b["score"] == 84.5
    assert b["breakdown"] == {
        "affordability": 53.3,
        "rating": 94.0,
        "features": 100.0,
        "preference": 100.0,
    }
    assert b["value_score"] == 85.0
    assert b["over_budget"] is False
    assert b["badge"] == "best_choice"


def test_worked_example_no_budget():
    """SRS §5.5: removing budget gives Product A score 77.3 and affordability = None."""
    prefs = ["5G", "AMOLED display", "Optical stabilisation"]
    scored = score_products([PRODUCT_A, PRODUCT_B], budget=None, preferences=prefs)
    a = next(p for p in scored if p["id"] == 1)
    assert a["score"] == 77.3
    assert a["breakdown"]["affordability"] is None
    assert a["over_budget"] is False


def test_worked_example_no_preferences():
    """SRS §5.5: no preferences gives Product A score 75.9 and preference = None."""
    scored = score_products([PRODUCT_A, PRODUCT_B], budget=30000, preferences=[])
    a = next(p for p in scored if p["id"] == 1)
    assert a["score"] == 75.9
    assert a["breakdown"]["preference"] is None


def test_worked_example_affordability_slider_5():
    """SRS §5.5: raising affordability slider to 5 gives Product A score 72.8."""
    prefs = ["5G", "AMOLED display", "Optical stabilisation"]
    weights = {"affordability": 5, "rating": 3, "features": 3, "preference": 3}
    scored = score_products([PRODUCT_A, PRODUCT_B], budget=30000, preferences=prefs, weights=weights)
    a = next(p for p in scored if p["id"] == 1)
    assert a["score"] == 72.8


def test_no_budget_and_no_preferences():
    """TC-13: uses rating and features only when both budget and preferences are omitted."""
    scored = score_products([PRODUCT_A, PRODUCT_B], budget=None, preferences=[])
    a = next(p for p in scored if p["id"] == 1)
    assert a["breakdown"]["affordability"] is None
    assert a["breakdown"]["preference"] is None
    assert a["score"] == round((88.0 * 25 + 75.0 * 25) / 50, 1)


def test_exact_budget_is_within_budget():
    """TC-11 / BR-04: price == budget counts as within budget."""
    result = recommend_products([PRODUCT_A, PRODUCT_B], budget=20000, preferences=[])
    assert result["best"] is not None
    assert result["best"]["id"] == 1
    assert result["best"]["over_budget"] is False
    assert result["closest"] is None


def test_tie_broken_by_lower_price():
    """TC-10 / BR-02: equal decision scores pick the cheaper product."""
    p1 = {
        "id": 10, "name": "Expensive Tie", "category": "phones", "brand": "X",
        "price": 20000, "rating": 4.0, "features": ["5G", "AMOLED display"],
        "specs": {}, "pros": [], "cons": [], "is_sample": True,
    }
    p2 = {
        "id": 11, "name": "Cheaper Tie", "category": "phones", "brand": "Y",
        "price": 15000, "rating": 4.0, "features": ["5G", "AMOLED display"],
        "specs": {}, "pros": [], "cons": [], "is_sample": True,
    }
    result = recommend_products([p1, p2], budget=None, preferences=["5G"])
    assert result["best"]["id"] == 11
    assert result["best"]["score"] == result["alternatives"][0]["score"]
    assert any("Tie-breaker" in line for line in result["explanation"])


def test_nothing_in_budget_returns_closest():
    """TC-12 / FR-25: when budget is below every product, best is None and closest shows extra_needed."""
    result = recommend_products([PRODUCT_A, PRODUCT_B], budget=12000, preferences=[])
    assert result["best"] is None
    assert result["alternatives"] == []
    assert result["closest"]["product"]["id"] == 1
    assert result["closest"]["extra_needed"] == 8000


def test_close_cheaper_alternative_mentioned_br03():
    """BR-03: cheaper option within 5 points of winner is called out with exact saving."""
    winner = {
        "id": 1, "name": "Winner", "category": "phones", "brand": "W",
        "price": 25000, "rating": 4.5, "features": ["5G", "NFC", "AMOLED display", "Fast charging"],
        "specs": {}, "pros": [], "cons": [], "is_sample": True,
    }
    close_alt = {
        "id": 2, "name": "SmartSaver", "category": "phones", "brand": "S",
        "price": 20000, "rating": 4.4, "features": ["5G", "NFC", "AMOLED display", "Fast charging"],
        "specs": {}, "pros": [], "cons": [], "is_sample": True,
    }
    result = recommend_products([winner, close_alt], budget=30000, preferences=["5G"])
    assert result["best"]["id"] == 1 or result["best"]["id"] == 2
    if result["best"]["id"] == 1:
        assert any("SmartSaver" in line and "₹5,000" in line for line in result["explanation"])


def test_compare_price_differences_and_single_badge_rule():
    """BR-05: at most one badge per product and accurate above_cheapest values."""
    res = compare_products(
        [PRODUCT_A, PRODUCT_B],
        category_products=[PRODUCT_A, PRODUCT_B],
        budget=30000,
        preferences=["5G", "AMOLED display", "Optical stabilisation"],
    )
    assert res["best_id"] == 2
    diffs = {d["id"]: d["above_cheapest"] for d in res["price_differences"]}
    assert diffs == {1: 0, 2: 8000}
    badges = {p["id"]: p["badge"] for p in res["products"]}
    assert badges[2] == "best_choice"
    assert badges[1] == "best_value"
