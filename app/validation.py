"""Input validation for API query parameters and JSON request bodies."""

from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import urlparse

from app.config import (
    CATEGORIES,
    CATEGORY_FEATURES,
    DEFAULT_SLIDER,
    MAX_BRAND_LEN,
    MAX_BUDGET_AMOUNT,
    MAX_CHAT_MESSAGE_LEN,
    MAX_COMPARE_ITEMS,
    MAX_DESCRIPTION_LEN,
    MAX_PRODUCT_NAME_LEN,
    MAX_SEARCH_QUERY_LEN,
    MAX_SLIDER,
    MAX_URL_LEN,
    MIN_CHAT_MESSAGE_LEN,
    MIN_COMPARE_ITEMS,
    MIN_SLIDER,
    SORT_OPTIONS,
    WEIGHT_KEYS,
)


class ValidationError(Exception):
    """Raised when request data fails validation."""

    def __init__(self, message: str, field: str | None = None, code: str = "invalid_input", status: int = 400):
        super().__init__(message)
        self.message = message
        self.field = field
        self.code = code
        self.status = status


def _is_bool(value: Any) -> bool:
    return isinstance(value, bool)


def validate_category(value: Any, *, required: bool = True) -> str | None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        if required:
            allowed = ", ".join(CATEGORIES)
            raise ValidationError(
                f"Choose a category: {allowed}.",
                field="category",
            )
        return None
    if not isinstance(value, str):
        raise ValidationError("Category must be text.", field="category")
    cleaned = value.strip().lower()
    if cleaned == "all" and not required:
        return None
    if cleaned not in CATEGORIES:
        allowed = ", ".join(CATEGORIES)
        raise ValidationError(
            f"Choose a valid category: {allowed}.",
            field="category",
        )
    return cleaned


def validate_budget(value: Any, *, field: str = "budget") -> float | None:
    """Validate optional budget. None or empty string means 'no budget'."""
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    if _is_bool(value):
        raise ValidationError("Enter a budget greater than zero.", field=field)
    if isinstance(value, (int, float)):
        num = float(value)
    elif isinstance(value, str):
        raw = value.strip().replace(",", "")
        try:
            num = float(raw)
        except ValueError as exc:
            raise ValidationError("Enter a numeric budget greater than zero.", field=field) from exc
    else:
        raise ValidationError("Enter a numeric budget greater than zero.", field=field)

    if not math.isfinite(num) or num <= 0:
        raise ValidationError("Enter a budget greater than zero.", field=field)
    if num > MAX_BUDGET_AMOUNT:
        raise ValidationError(
            f"Budget cannot exceed ₹{int(MAX_BUDGET_AMOUNT):,}.",
            field=field,
        )
    return num


def validate_search_query(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError("Search text must be a string.", field="q")
    cleaned = value.strip()
    if len(cleaned) > MAX_SEARCH_QUERY_LEN:
        raise ValidationError(
            f"Search text must be {MAX_SEARCH_QUERY_LEN} characters or fewer.",
            field="q",
        )
    return cleaned


def validate_product_id(raw_id: Any, *, field: str = "id") -> int:
    if _is_bool(raw_id):
        raise ValidationError("Product ID must be a positive integer.", field=field)
    if isinstance(raw_id, int):
        product_id = raw_id
    elif isinstance(raw_id, str) and raw_id.strip().isdigit():
        product_id = int(raw_id.strip())
    else:
        raise ValidationError("Product ID must be a positive integer.", field=field)
    if product_id <= 0:
        raise ValidationError("Product ID must be a positive integer.", field=field)
    return product_id


def validate_compare_ids(value: Any) -> list[int]:
    if not isinstance(value, list):
        raise ValidationError("Provide a list of 2 to 4 product IDs.", field="ids")
    if len(value) < MIN_COMPARE_ITEMS:
        raise ValidationError(
            f"Select at least {MIN_COMPARE_ITEMS} products to compare.",
            field="ids",
        )
    if len(value) > MAX_COMPARE_ITEMS:
        raise ValidationError("You can compare up to four products.", field="ids")

    result: list[int] = []
    seen: set[int] = set()
    for item in value:
        if _is_bool(item) or not isinstance(item, int) or item <= 0:
            raise ValidationError("Every product ID must be a positive integer.", field="ids")
        if item in seen:
            raise ValidationError("Select distinct products to compare.", field="ids")
        seen.add(item)
        result.append(item)
    return result


def validate_preferences(value: Any, category: str | None = None) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError("Preferences must be a list of feature names.", field="preferences")
    if len(value) > 20:
        raise ValidationError("Select at most 20 preferred features.", field="preferences")

    allowed_map: dict[str, str] = {}
    if category and category in CATEGORY_FEATURES:
        allowed_map = {feat.lower(): feat for feat in CATEGORY_FEATURES[category]}

    cleaned_list: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValidationError("Every preference must be a feature name string.", field="preferences")
        feat = item.strip()
        if not feat or len(feat) > 80:
            raise ValidationError("Feature names must be between 1 and 80 characters.", field="preferences")
        key = feat.lower()
        if allowed_map:
            if key not in allowed_map:
                raise ValidationError(
                    f"'{feat}' is not a valid feature for {category}.",
                    field="preferences",
                )
            canonical = allowed_map[key]
        else:
            canonical = feat
        if canonical.lower() not in seen:
            seen.add(canonical.lower())
            cleaned_list.append(canonical)
    return cleaned_list


def validate_weights(value: Any) -> dict[str, int]:
    defaults = {key: DEFAULT_SLIDER for key in WEIGHT_KEYS}
    if value is None:
        return defaults
    if not isinstance(value, dict):
        raise ValidationError(
            "Weights must be an object with affordability, rating, features, and preference.",
            field="weights",
        )

    for key in value:
        if key not in WEIGHT_KEYS:
            raise ValidationError(
                f"Unknown weight key '{key}'. Allowed: {', '.join(WEIGHT_KEYS)}.",
                field="weights",
            )

    result = dict(defaults)
    for key in WEIGHT_KEYS:
        if key not in value or value[key] is None:
            continue
        raw = value[key]
        if _is_bool(raw) or not isinstance(raw, int):
            raise ValidationError(
                f"Weight '{key}' must be an integer from {MIN_SLIDER} to {MAX_SLIDER}.",
                field=f"weights.{key}",
            )
        if raw < MIN_SLIDER or raw > MAX_SLIDER:
            raise ValidationError(
                f"Weight '{key}' must be between {MIN_SLIDER} and {MAX_SLIDER}.",
                field=f"weights.{key}",
            )
        result[key] = raw
    return result


def validate_chat_message(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError("Enter a question between 1 and 500 characters.", field="message")
    cleaned = value.strip()
    if len(cleaned) < MIN_CHAT_MESSAGE_LEN:
        raise ValidationError("Please type a question before sending.", field="message")
    if len(cleaned) > MAX_CHAT_MESSAGE_LEN:
        raise ValidationError(
            f"Message must be {MAX_CHAT_MESSAGE_LEN} characters or fewer.",
            field="message",
        )
    return cleaned


def validate_chat_context(value: Any) -> dict[str, Any]:
    if value is None:
        return {"category": None, "budget": None, "preferences": [], "ids": []}
    if not isinstance(value, dict):
        raise ValidationError("Context must be an object.", field="context")

    category = validate_category(value.get("category"), required=False)
    budget = validate_budget(value.get("budget"), field="context.budget")
    preferences = validate_preferences(value.get("preferences"), category=category)

    raw_ids = value.get("ids")
    ids: list[int] = []
    if raw_ids is not None:
        if not isinstance(raw_ids, list):
            raise ValidationError("Context ids must be a list of product IDs.", field="context.ids")
        if len(raw_ids) > MAX_COMPARE_ITEMS:
            raise ValidationError(
                f"Context can hold at most {MAX_COMPARE_ITEMS} product IDs.",
                field="context.ids",
            )
        seen: set[int] = set()
        for item in raw_ids:
            if _is_bool(item) or not isinstance(item, int) or item <= 0:
                raise ValidationError(
                    "Context product IDs must be positive integers.",
                    field="context.ids",
                )
            if item not in seen:
                seen.add(item)
                ids.append(item)

    return {
        "category": category,
        "budget": budget,
        "preferences": preferences,
        "ids": ids,
    }


def require_json_object(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.", field=None)
    return payload


_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")


def _clean_text(value: Any, *, field: str, min_len: int = 0, max_len: int = 200, label: str | None = None) -> str:
    display = label or field.capitalize()
    if value is None:
        cleaned = ""
    elif isinstance(value, str):
        cleaned = _CONTROL_CHAR_RE.sub("", value).strip()
    else:
        raise ValidationError(f"{display} must be text.", field=field)
    if len(cleaned) < min_len:
        raise ValidationError(f"{display} is required (at least {min_len} characters).", field=field)
    if len(cleaned) > max_len:
        raise ValidationError(f"{display} must be {max_len} characters or fewer.", field=field)
    return cleaned


def validate_safe_url(value: Any, *, field: str) -> str:
    """Allow only empty strings or valid http/https URLs (blocks javascript:, data:, file:, etc.)."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError("URL must be text.", field=field)
    cleaned = value.strip()
    if cleaned == "":
        return ""
    if _CONTROL_CHAR_RE.search(cleaned) or any(ch.isspace() for ch in cleaned):
        raise ValidationError("Enter a valid http:// or https:// URL without spaces.", field=field)
    if len(cleaned) > MAX_URL_LEN:
        raise ValidationError(f"URL must be {MAX_URL_LEN} characters or fewer.", field=field)
    if cleaned.startswith("//"):
        raise ValidationError("URL must start with http:// or https://.", field=field)

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValidationError("Only http:// and https:// URLs are allowed.", field=field)
    if parsed.username is not None or parsed.password is not None:
        raise ValidationError("URLs must not contain embedded credentials.", field=field)
    host = (parsed.hostname or "").strip().lower()
    if not host or host in (".", "..") or host.startswith(".") or host.endswith("."):
        raise ValidationError("Enter a complete URL (for example, https://example.com/item).", field=field)
    if "." not in host and host != "localhost":
        raise ValidationError("Enter a complete URL (for example, https://example.com/item).", field=field)
    return cleaned


def validate_brand_filter(value: Any) -> str:
    return _clean_text(value, field="brand", min_len=0, max_len=MAX_BRAND_LEN, label="Brand")


def validate_min_price(value: Any) -> float | None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    if _is_bool(value):
        raise ValidationError("Minimum price must be a number.", field="min_price")
    if isinstance(value, (int, float)):
        num = float(value)
    elif isinstance(value, str):
        raw = value.strip().replace(",", "")
        try:
            num = float(raw)
        except ValueError as exc:
            raise ValidationError("Minimum price must be a number.", field="min_price") from exc
    else:
        raise ValidationError("Minimum price must be a number.", field="min_price")
    if not math.isfinite(num) or num < 0:
        raise ValidationError("Minimum price cannot be negative.", field="min_price")
    if num > MAX_BUDGET_AMOUNT:
        raise ValidationError(f"Minimum price cannot exceed ₹{int(MAX_BUDGET_AMOUNT):,}.", field="min_price")
    return num


def validate_sort(value: Any) -> str:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return "default"
    if not isinstance(value, str):
        raise ValidationError("Sort option must be text.", field="sort")
    cleaned = value.strip().lower()
    if cleaned not in SORT_OPTIONS:
        raise ValidationError(
            f"Invalid sort option. Allowed: {', '.join(SORT_OPTIONS)}.",
            field="sort",
        )
    return cleaned


def _validate_string_list(value: Any, *, field: str, max_items: int = 10, max_len: int = 120) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(f"{field.capitalize()} must be a list of strings.", field=field)
    if len(value) > max_items:
        raise ValidationError(f"{field.capitalize()} can have at most {max_items} items.", field=field)
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ValidationError(f"Each item in {field} must be text.", field=field)
        cleaned = _CONTROL_CHAR_RE.sub("", item).strip()
        if cleaned:
            if len(cleaned) > max_len:
                raise ValidationError(f"Each item in {field} must be {max_len} characters or fewer.", field=field)
            out.append(cleaned)
    return out


def _validate_specs(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationError("Specs must be an object of key/value text pairs.", field="specs")
    if len(value) > 15:
        raise ValidationError("Specs can contain at most 15 entries.", field="specs")
    out: dict[str, str] = {}
    for k, v in value.items():
        if not isinstance(k, str) or _is_bool(v) or not isinstance(v, (str, int, float)):
            raise ValidationError("Spec keys and values must be text or numbers.", field="specs")
        ck = _CONTROL_CHAR_RE.sub("", k).strip()
        cv = _CONTROL_CHAR_RE.sub("", str(v)).strip()
        if ck and cv:
            if len(ck) > 60 or len(cv) > 120:
                raise ValidationError("Spec keys (<=60) or values (<=120) are too long.", field="specs")
            out[ck] = cv
    return out


def validate_product_payload(payload: dict[str, Any], *, partial: bool = False, existing_category: str | None = None) -> dict[str, Any]:
    """Validate create or update payload for user-added custom products (is_sample = 0)."""
    data: dict[str, Any] = {}

    if not partial or "name" in payload:
        data["name"] = _clean_text(payload.get("name"), field="name", min_len=2, max_len=MAX_PRODUCT_NAME_LEN, label="Product name")

    if not partial or "category" in payload:
        cat = validate_category(payload.get("category"), required=True)
        assert cat is not None
        data["category"] = cat
    effective_category = data.get("category", existing_category)

    if not partial or "brand" in payload:
        data["brand"] = _clean_text(payload.get("brand"), field="brand", min_len=1, max_len=MAX_BRAND_LEN, label="Brand")

    if not partial or "price" in payload:
        raw_price = payload.get("price")
        if raw_price is None or (isinstance(raw_price, str) and raw_price.strip() == ""):
            raise ValidationError("Price is required and must be greater than zero.", field="price")
        price_val = validate_budget(raw_price, field="price")
        if price_val is None or price_val < 1:
            raise ValidationError("Price must be at least ₹1.", field="price")
        data["price"] = int(round(price_val))

    if not partial or "rating" in payload:
        raw_rating = payload.get("rating")
        if raw_rating is None or (isinstance(raw_rating, str) and raw_rating.strip() == ""):
            data["rating"] = 4.0
        elif _is_bool(raw_rating):
            raise ValidationError("Rating must be a number from 0 to 5.", field="rating")
        else:
            try:
                r = float(raw_rating)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Rating must be a number from 0 to 5.", field="rating") from exc
            if not math.isfinite(r) or r < 0 or r > 5:
                raise ValidationError("Rating must be between 0 and 5.", field="rating")
            data["rating"] = round(r, 1)

    if not partial or "description" in payload:
        data["description"] = _clean_text(
            payload.get("description"),
            field="description",
            min_len=0,
            max_len=MAX_DESCRIPTION_LEN,
            label="Description",
        )

    if not partial or "image_url" in payload:
        data["image_url"] = validate_safe_url(payload.get("image_url"), field="image_url")

    if not partial or "product_link" in payload:
        data["product_link"] = validate_safe_url(payload.get("product_link"), field="product_link")

    if not partial or "features" in payload:
        data["features"] = validate_preferences(payload.get("features"), category=effective_category)

    if not partial or "pros" in payload:
        data["pros"] = _validate_string_list(payload.get("pros"), field="pros")

    if not partial or "cons" in payload:
        data["cons"] = _validate_string_list(payload.get("cons"), field="cons")

    if not partial or "specs" in payload:
        data["specs"] = _validate_specs(payload.get("specs"))

    return data
