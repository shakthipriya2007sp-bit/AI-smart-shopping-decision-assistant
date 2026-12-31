"""Unit tests for the rule-based chatbot intents and INR amount parser."""

from __future__ import annotations

import pytest

from app.chatbot import parse_amount, respond_to_message
from data.seed import SAMPLE_PRODUCTS


def _seeded_list():
    return [dict(p, id=idx + 1) for idx, p in enumerate(SAMPLE_PRODUCTS)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("best phone under 25000", 25000.0),
        ("best phone under 25,000", 25000.0),
        ("best phone under 25k", 25000.0),
        ("under ₹30,000 please", 30000.0),
        ("laptop under 1.2 lakh", 120000.0),
        ("laptop under 55.5k", 55500.0),
        ("no price here", None),
    ],
)
def test_parse_amount_formats(text, expected):
    assert parse_amount(text) == expected


def test_intent_best_in_budget():
    """TC-14: Best phone under 25k returns an eligible phone and logs history entry."""
    res = respond_to_message("Best phone under 25k?", {}, _seeded_list())
    assert res["intent"] == "best_budget"
    assert res["product_ids"]
    assert res["history_entry"] is not None
    assert "₹25,000" in res["reply"]


def test_intent_best_missing_budget_asks_user():
    """TC-15: Asking for best laptop with no budget prompts for budget."""
    res = respond_to_message("Best laptop?", {}, _seeded_list())
    assert res["intent"] == "best_budget"
    assert "budget" in res["reply"].lower()
    assert res["history_entry"] is None


def test_intent_better_value():
    res = respond_to_message("Which one gives better value?", {"category": "phones", "ids": [1, 2]}, _seeded_list())
    assert res["intent"] == "better_value"
    assert "value score" in res["reply"].lower()
    assert res["product_ids"]


def test_intent_expensive_vs_affordable():
    res = respond_to_message(
        "Is the costly one worth it?",
        {"category": "phones", "budget": 30000, "ids": [1, 2]},
        _seeded_list(),
    )
    assert res["intent"] == "expensive_vs_affordable"
    assert "price gap" in res["reply"].lower()
    assert "score gap" in res["reply"].lower()


def test_intent_better_features():
    res = respond_to_message("Which laptop has more features?", {"category": "laptops"}, _seeded_list())
    assert res["intent"] == "better_features"
    assert "features" in res["reply"].lower()
    assert res["product_ids"]


def test_unknown_intent_fallback():
    """TC-16: Unrelated question returns helpful fallback with suggestions."""
    res = respond_to_message("What is the weather in Chennai tomorrow?", {}, _seeded_list())
    assert res["intent"] == "unknown"
    assert res["product_ids"] == []
    assert len(res["suggestions"]) >= 3


def test_new_category_detection():
    from app.chatbot import detect_category

    assert detect_category("best air purifier under 15k", None) == "home_appliances"
    assert detect_category("running shoes under 5k", None) == "fashion"
    assert detect_category("100W GaN charger", None) == "accessories"
    assert detect_category("4k smart tv under 30k", None) == "electronics"
