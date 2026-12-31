"""Page and REST API routes for the AI Smart Shopping Decision Assistant."""

from __future__ import annotations

import sqlite3
from typing import Any

from flask import Blueprint, jsonify, render_template, request

from app.chatbot import detect_category, parse_amount, respond_to_message
from app.config import (
    CATEGORIES,
    CATEGORY_FEATURES,
    CATEGORY_LABELS,
    DEFAULT_SLIDER,
    MAX_SLIDER,
    MIN_SLIDER,
    SAMPLE_DATA_NOTICE,
)
from app.database import (
    add_history_entry,
    add_to_wishlist,
    clear_history,
    create_custom_product,
    delete_custom_product,
    get_dashboard_stats,
    get_product_by_id,
    get_product_by_name_ci,
    get_products_by_ids,
    get_wishlist_count,
    get_wishlist_ids,
    list_brands,
    list_history,
    list_products,
    list_wishlist,
    remove_from_wishlist,
    suggest_products,
    update_custom_product,
)
from app.scoring import compare_products, format_inr, recommend_products, score_products
from app.validation import (
    ValidationError,
    require_json_object,
    validate_brand_filter,
    validate_budget,
    validate_category,
    validate_chat_context,
    validate_chat_message,
    validate_compare_ids,
    validate_min_price,
    validate_preferences,
    validate_product_id,
    validate_product_payload,
    validate_search_query,
    validate_sort,
    validate_weights,
)

bp = Blueprint("main", __name__)


def error_response(code: str, message: str, field: str | None = None, status: int = 400):
    return jsonify({"error": {"code": code, "message": message, "field": field}}), status


def _common_ctx(active_page: str) -> dict[str, Any]:
    return {
        "active_page": active_page,
        "categories": CATEGORIES,
        "category_labels": CATEGORY_LABELS,
        "category_features": CATEGORY_FEATURES,
        "sample_notice": SAMPLE_DATA_NOTICE,
        "wishlist_count": get_wishlist_count(),
    }


# ---------- Page Routes ----------


@bp.route("/favicon.ico")
def favicon():
    return ("", 204)


@bp.route("/")
def index_page():
    return render_template(
        "index.html",
        **_common_ctx("home"),
        default_slider=DEFAULT_SLIDER,
        min_slider=MIN_SLIDER,
        max_slider=MAX_SLIDER,
    )


@bp.route("/dashboard")
def dashboard_page():
    return render_template("dashboard.html", **_common_ctx("dashboard"))


@bp.route("/compare")
def compare_page():
    return render_template("compare.html", **_common_ctx("compare"))


@bp.route("/recommendation")
def recommendation_page():
    return render_template("recommend.html", **_common_ctx("recommendation"))


@bp.route("/wishlist")
def wishlist_page():
    return render_template("wishlist.html", **_common_ctx("wishlist"))


@bp.route("/manage-products")
def manage_products_page():
    return render_template("manage_products.html", **_common_ctx("manage"))


@bp.route("/chat")
def chat_page():
    return render_template("chat.html", **_common_ctx("chat"))


@bp.route("/history")
def history_page():
    return render_template("history.html", **_common_ctx("history"))


# ---------- API Routes (API-01 .. API-07 + Part 3 Extensions) ----------


@bp.route("/api/products", methods=["GET"])
def api_list_products():
    q = validate_search_query(request.args.get("q", ""))
    category = validate_category(request.args.get("category"), required=False)
    brand = validate_brand_filter(request.args.get("brand", ""))
    min_price = validate_min_price(request.args.get("min_price"))
    max_price = validate_budget(request.args.get("max_price"), field="max_price")
    sort = validate_sort(request.args.get("sort"))

    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValidationError(
            "Minimum price cannot be greater than maximum price.",
            field="min_price",
        )

    products = list_products(
        q=q,
        category=category,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
    )
    return jsonify({"products": products})


@bp.route("/api/products/brands", methods=["GET"])
def api_list_brands():
    category = validate_category(request.args.get("category"), required=False)
    return jsonify({"brands": list_brands(category=category)})


@bp.route("/api/products/suggest", methods=["GET"])
def api_suggest_products():
    q = validate_search_query(request.args.get("q", ""))
    if not q:
        return jsonify({"suggestions": []})
    return jsonify({"suggestions": suggest_products(q, limit=8)})


@bp.route("/api/products/recommend-query", methods=["GET"])
def api_recommend_from_query():
    """Smart recommendation based on search query, category, and optional budget."""
    q = validate_search_query(request.args.get("q", ""))
    budget = validate_budget(request.args.get("budget"), field="budget")
    category = validate_category(request.args.get("category"), required=False)

    parsed_budget = budget if budget is not None else parse_amount(q)
    detected_cat = category if category is not None else detect_category(q, None)

    matches = list_products(q=q, category=category) if q else list_products(category=category)
    if not matches and detected_cat:
        matches = list_products(category=detected_cat)

    if not matches:
        return jsonify(
            {
                "query": q,
                "budget_used": parsed_budget,
                "category_used": detected_cat,
                "best_value": None,
                "best_pick": None,
                "lowest_price": None,
                "match_count": 0,
                "summary": "No matching products found. Try a broader search or adjust filters.",
            }
        )

    # Group by category to score fairly within each category's feature count & value baseline.
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for p in matches:
        by_cat.setdefault(p["category"], []).append(p)

    scored_all: list[dict[str, Any]] = []
    for cat_key, subset in by_cat.items():
        full_pool = list_products(category=cat_key)
        scored_all.extend(
            score_products(
                subset,
                budget=parsed_budget,
                preferences=[],
                weights=None,
                category_products=full_pool,
            )
        )

    lowest = sorted(scored_all, key=lambda p: (p["price"], -p["score"]))[0]
    best_value = sorted(scored_all, key=lambda p: (-p["value_score"], p["price"]))[0]
    eligible = sorted(
        (p for p in scored_all if not p["over_budget"]),
        key=lambda p: (-p["score"], p["price"]),
    )
    best_pick = eligible[0] if eligible else None

    if best_pick is not None:
        budget_note = f" within {format_inr(parsed_budget)}" if parsed_budget else ""
        summary = (
            f"Best pick{budget_note}: {best_pick['name']} ({format_inr(best_pick['price'])}, "
            f"score {best_pick['score']:.1f}). Best value: {best_value['name']} ({best_value['value_score']:.1f}/100)."
        )
    else:
        extra = int(round(lowest["price"] - (parsed_budget or 0)))
        summary = (
            f"Nothing matches within {format_inr(parsed_budget or 0)}. "
            f"Closest option is {lowest['name']} at {format_inr(lowest['price'])} (+{format_inr(extra)} more)."
        )

    return jsonify(
        {
            "query": q,
            "budget_used": parsed_budget,
            "category_used": detected_cat,
            "best_pick": best_pick,
            "best_value": best_value,
            "lowest_price": lowest,
            "match_count": len(scored_all),
            "summary": summary,
        }
    )


@bp.route("/api/products", methods=["POST"])
def api_create_product():
    payload = require_json_object(request.get_json(silent=True))
    data = validate_product_payload(payload, partial=False)

    if get_product_by_name_ci(data["name"]) is not None:
        return error_response(
            "duplicate",
            f"A product named '{data['name']}' already exists.",
            field="name",
            status=409,
        )

    try:
        product = create_custom_product(data)
    except sqlite3.IntegrityError:
        return error_response(
            "duplicate",
            f"A product named '{data['name']}' already exists.",
            field="name",
            status=409,
        )
    return jsonify({"product": product}), 201


@bp.route("/api/products/<raw_id>", methods=["GET"])
def api_get_product(raw_id: str):
    product_id = validate_product_id(raw_id, field="id")
    product = get_product_by_id(product_id)
    if product is None:
        return error_response(
            "not_found",
            f"Product with ID {product_id} was not found.",
            field="id",
            status=404,
        )
    return jsonify({"product": product})


@bp.route("/api/products/<raw_id>", methods=["PUT"])
def api_update_product(raw_id: str):
    product_id = validate_product_id(raw_id, field="id")
    existing = get_product_by_id(product_id)
    if existing is None:
        return error_response(
            "not_found",
            f"Product with ID {product_id} was not found.",
            field="id",
            status=404,
        )
    if existing["is_sample"]:
        return error_response(
            "forbidden",
            "Sample products cannot be edited. Add a custom product instead.",
            field="id",
            status=403,
        )

    payload = require_json_object(request.get_json(silent=True))
    data = validate_product_payload(
        payload,
        partial=True,
        existing_category=existing["category"],
    )
    if "name" in data and get_product_by_name_ci(data["name"], exclude_id=product_id) is not None:
        return error_response(
            "duplicate",
            f"Another product named '{data['name']}' already exists.",
            field="name",
            status=409,
        )

    try:
        updated = update_custom_product(product_id, data)
    except sqlite3.IntegrityError:
        return error_response(
            "duplicate",
            f"Another product named '{data.get('name', '')}' already exists.",
            field="name",
            status=409,
        )
    return jsonify({"product": updated})


@bp.route("/api/products/<raw_id>", methods=["DELETE"])
def api_delete_product(raw_id: str):
    product_id = validate_product_id(raw_id, field="id")
    existing = get_product_by_id(product_id)
    if existing is None:
        return error_response(
            "not_found",
            f"Product with ID {product_id} was not found.",
            field="id",
            status=404,
        )
    if existing["is_sample"]:
        return error_response(
            "forbidden",
            "Sample products are protected and cannot be deleted.",
            field="id",
            status=403,
        )

    delete_custom_product(product_id)
    return jsonify({"deleted_id": product_id})


# ---------- Wishlist Routes ----------


@bp.route("/api/wishlist", methods=["GET"])
def api_get_wishlist():
    items = list_wishlist()
    return jsonify({"items": items, "ids": [i["id"] for i in items], "count": len(items)})


@bp.route("/api/wishlist", methods=["POST"])
def api_add_wishlist():
    payload = require_json_object(request.get_json(silent=True))
    product_id = validate_product_id(payload.get("product_id"), field="product_id")
    item = add_to_wishlist(product_id)
    if item is None:
        return error_response(
            "not_found",
            f"Product with ID {product_id} was not found.",
            field="product_id",
            status=404,
        )
    return jsonify({"item": item, "wishlist_count": get_wishlist_count(), "ids": get_wishlist_ids()}), 201


@bp.route("/api/wishlist/<raw_id>", methods=["DELETE"])
def api_remove_wishlist(raw_id: str):
    product_id = validate_product_id(raw_id, field="product_id")
    removed = remove_from_wishlist(product_id)
    if not removed:
        return error_response(
            "not_found",
            "This product is not in your wishlist.",
            field="product_id",
            status=404,
        )
    return jsonify(
        {"removed_id": product_id, "wishlist_count": get_wishlist_count(), "ids": get_wishlist_ids()}
    )


# ---------- Dashboard Analytics Route ----------


@bp.route("/api/dashboard", methods=["GET"])
def api_dashboard():
    stats = get_dashboard_stats()
    all_products = list_products()

    best_value_product = None
    top_rated_product = None
    if all_products:
        by_cat: dict[str, list[dict[str, Any]]] = {}
        for p in all_products:
            by_cat.setdefault(p["category"], []).append(p)
        scored_all: list[dict[str, Any]] = []
        for pool in by_cat.values():
            scored_all.extend(score_products(pool, category_products=pool))

        # Prefer products with full feature ratings for cross-category highlight.
        best_value_product = sorted(
            scored_all,
            key=lambda p: (-p["value_score"], -p["rating"], p["price"]),
        )[0]
        top_rated_product = sorted(
            scored_all,
            key=lambda p: (-p["rating"], -p["value_score"], p["price"]),
        )[0]

    stats["best_value"] = best_value_product
    stats["top_rated"] = top_rated_product
    stats["wishlist_ids"] = get_wishlist_ids()
    return jsonify(stats)


# ---------- Existing Core API Routes (Compare, Recommend, Chat, History) ----------


@bp.route("/api/compare", methods=["POST"])
def api_compare():
    payload = require_json_object(request.get_json(silent=True))
    ids = validate_compare_ids(payload.get("ids"))
    budget = validate_budget(payload.get("budget"))
    weights = validate_weights(payload.get("weights"))

    found = get_products_by_ids(ids)
    by_id = {p["id"]: p for p in found}
    missing = [pid for pid in ids if pid not in by_id]
    if missing:
        return error_response(
            "not_found",
            f"Product ID {missing[0]} does not exist.",
            field="ids",
            status=404,
        )

    ordered_selected = [by_id[pid] for pid in ids]
    categories = {p["category"] for p in ordered_selected}
    if len(categories) > 1:
        raise ValidationError(
            "Compare products from the same category.",
            field="ids",
        )

    category = ordered_selected[0]["category"]
    preferences = validate_preferences(payload.get("preferences"), category=category)
    category_pool = list_products(category=category)

    result = compare_products(
        ordered_selected,
        category_products=category_pool,
        budget=budget,
        preferences=preferences,
        weights=weights,
    )

    names = [p["name"] for p in ordered_selected]
    if len(names) == 2:
        names_text = f"{names[0]} & {names[1]}"
    else:
        names_text = ", ".join(names[:-1]) + f" & {names[-1]}"
    summary = f"Compared {names_text}"
    if budget is not None:
        summary += f" (budget {format_inr(budget)})"

    add_history_entry(
        entry_type="comparison",
        summary=summary,
        product_ids=ids,
        request_data={
            "category": category,
            "budget": budget,
            "preferences": preferences,
            "weights": weights,
            "ids": ids,
        },
    )

    return jsonify(result)


@bp.route("/api/recommend", methods=["POST"])
def api_recommend():
    payload = require_json_object(request.get_json(silent=True))
    category = validate_category(payload.get("category"), required=True)
    assert category is not None
    budget = validate_budget(payload.get("budget"))
    preferences = validate_preferences(payload.get("preferences"), category=category)
    weights = validate_weights(payload.get("weights"))

    category_pool = list_products(category=category)
    result = recommend_products(
        category_pool,
        budget=budget,
        preferences=preferences,
        weights=weights,
    )

    best = result["best"]
    if best is not None:
        budget_part = f" under {format_inr(budget)}" if budget is not None else " (no budget limit)"
        summary = f"{best['name']} recommended{budget_part}"
        product_ids = [best["id"]]
    elif result["closest"] is not None:
        cp = result["closest"]["product"]
        summary = f"No {category} within {format_inr(budget or 0)}; closest {cp['name']}"
        product_ids = [cp["id"]]
    else:
        summary = f"No {category} products available"
        product_ids = []

    add_history_entry(
        entry_type="recommendation",
        summary=summary,
        product_ids=product_ids,
        request_data={
            "category": category,
            "budget": budget,
            "preferences": preferences,
            "weights": weights,
        },
    )

    return jsonify(result)


@bp.route("/api/chat", methods=["POST"])
def api_chat():
    payload = require_json_object(request.get_json(silent=True))
    message = validate_chat_message(payload.get("message"))
    context = validate_chat_context(payload.get("context"))

    all_products = list_products()
    chat_result = respond_to_message(message, context, all_products)

    history_entry = chat_result.get("history_entry")
    if history_entry:
        add_history_entry(
            entry_type=history_entry["type"],
            summary=history_entry["summary"],
            product_ids=history_entry["product_ids"],
            request_data=history_entry["request"],
        )

    return jsonify(
        {
            "reply": chat_result["reply"],
            "product_ids": chat_result["product_ids"],
            "suggestions": chat_result["suggestions"],
        }
    )


@bp.route("/api/history", methods=["GET"])
def api_get_history():
    return jsonify({"items": list_history()})


@bp.route("/api/history", methods=["DELETE"])
def api_delete_history():
    deleted = clear_history()
    return jsonify({"deleted": deleted})
