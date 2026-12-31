"""Unit tests for request validation rules."""

from __future__ import annotations

import pytest

from app.validation import (
    ValidationError,
    validate_budget,
    validate_category,
    validate_chat_message,
    validate_compare_ids,
    validate_preferences,
    validate_weights,
)


@pytest.mark.parametrize("bad_budget", [0, -1, -5000, "abc", "0", "-10", True, float("inf"), float("nan")])
def test_invalid_budget_rejected(bad_budget):
    with pytest.raises(ValidationError) as exc_info:
        validate_budget(bad_budget)
    assert exc_info.value.field == "budget"


def test_valid_and_optional_budgets():
    assert validate_budget(None) is None
    assert validate_budget("") is None
    assert validate_budget(30000) == 30000.0
    assert validate_budget("25,000") == 25000.0


def test_invalid_category_rejected():
    with pytest.raises(ValidationError):
        validate_category("tablets")
    with pytest.raises(ValidationError):
        validate_category("", required=True)
    assert validate_category("", required=False) is None
    assert validate_category("Phones") == "phones"


def test_compare_ids_bounds_and_duplicates():
    with pytest.raises(ValidationError):
        validate_compare_ids([1])
    with pytest.raises(ValidationError):
        validate_compare_ids([1, 2, 3, 4, 5])
    with pytest.raises(ValidationError):
        validate_compare_ids([1, 1])
    with pytest.raises(ValidationError):
        validate_compare_ids(["1", 2])
    with pytest.raises(ValidationError):
        validate_compare_ids([True, 2])
    assert validate_compare_ids([1, 2, 3]) == [1, 2, 3]


def test_preferences_category_enforcement():
    assert validate_preferences(["5g", "AMOLED display"], category="phones") == ["5G", "AMOLED display"]
    with pytest.raises(ValidationError):
        validate_preferences(["Thunderbolt"], category="phones")


def test_weights_validation():
    assert validate_weights(None) == {"affordability": 3, "rating": 3, "features": 3, "preference": 3}
    assert validate_weights({"affordability": 5}) == {"affordability": 5, "rating": 3, "features": 3, "preference": 3}
    with pytest.raises(ValidationError):
        validate_weights({"affordability": 6})
    with pytest.raises(ValidationError):
        validate_weights({"affordability": 0})
    with pytest.raises(ValidationError):
        validate_weights({"unknown": 3})


def test_chat_message_length_bounds():
    with pytest.raises(ValidationError):
        validate_chat_message("")
    with pytest.raises(ValidationError):
        validate_chat_message("   ")
    with pytest.raises(ValidationError):
        validate_chat_message("a" * 501)
    assert validate_chat_message("  Best phone under 25k?  ") == "Best phone under 25k?"
