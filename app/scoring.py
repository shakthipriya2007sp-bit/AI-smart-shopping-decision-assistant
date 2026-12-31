"""Transparent decision scoring engine, value scoring, badges, and explanations.

Implements SRS Section 5 formulas and business rules BR-01 through BR-06.
Uses only stored product attributes and calculated scores (no invented facts).
"""

from __future__ import annotations

from typing import Any

from app.config import (
    BASE_WEIGHTS,
    CLOSE_ALTERNATIVE_POINT_GAP,
    DEFAULT_SLIDER,
    MAX_RECOMMEND_ALTERNATIVES,
    WEIGHT_KEYS,
)


def format_inr(amount: float | int) -> str:
    """Format a number in Indian rupee grouping, e.g. ₹25,000 or ₹1,20,000."""
    rounded = int(round(amount))
    sign = "-" if rounded < 0 else ""
    digits = str(abs(rounded))
    if len(digits) <= 3:
        return f"{sign}₹{digits}"
    last_three = digits[-3:]
    rest = digits[:-3]
    groups: list[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return f"{sign}₹{','.join(groups)},{last_three}"


def normalize_weights(weights: dict[str, int] | None) -> dict[str, int]:
    """Ensure all four slider keys are present with default 3."""
    result = {k: DEFAULT_SLIDER for k in WEIGHT_KEYS}
    if weights:
        for k in WEIGHT_KEYS:
            if k in weights and weights[k] is not None:
                result[k] = int(weights[k])
    return result


def compute_product_factors(
    product: dict[str, Any],
    *,
    budget: float | None,
    preferences: list[str],
    max_feature_count: int,
    weights: dict[str, int],
) -> dict[str, Any]:
    """Compute unrounded and rounded factor scores, decision score, and raw value."""
    price = float(product["price"])
    rating = float(product["rating"])
    features: list[str] = list(product.get("features") or [])
    feat_set_lower = {f.strip().lower() for f in features}

    # Budget check (BR-04: price == budget is within budget).
    has_budget = budget is not None and budget > 0
    over_budget = bool(has_budget and price > budget)

    # 1. Affordability (0-100), dropped (None) if no budget.
    if has_budget:
        if over_budget:
            aff_raw: float | None = 0.0
        else:
            aff_raw = max(0.0, 100.0 * (1.0 - 0.5 * price / float(budget)))
    else:
        aff_raw = None

    # 2. Rating (0-100).
    rat_raw = max(0.0, min(100.0, (rating / 5.0) * 100.0))

    # 3. Features (0-100).
    if max_feature_count > 0:
        feat_raw = (len(features) / max_feature_count) * 100.0
    else:
        feat_raw = 0.0

    # 4. Preference match (0-100), dropped (None) if no preferences selected.
    cleaned_prefs = [p.strip() for p in preferences if p and p.strip()]
    matched_prefs: list[str] = []
    if cleaned_prefs:
        matched_prefs = [p for p in cleaned_prefs if p.lower() in feat_set_lower]
        pref_raw: float | None = (len(matched_prefs) / len(cleaned_prefs)) * 100.0
    else:
        pref_raw = None

    # Effective weights = base_weight * slider / 3.
    active_terms: list[tuple[float, float]] = []
    if aff_raw is not None:
        active_terms.append((aff_raw, BASE_WEIGHTS["affordability"] * (weights["affordability"] / 3.0)))
    active_terms.append((rat_raw, BASE_WEIGHTS["rating"] * (weights["rating"] / 3.0)))
    active_terms.append((feat_raw, BASE_WEIGHTS["features"] * (weights["features"] / 3.0)))
    if pref_raw is not None:
        active_terms.append((pref_raw, BASE_WEIGHTS["preference"] * (weights["preference"] / 3.0)))

    total_weight = sum(w for _, w in active_terms)
    score_raw = (
        sum(val * w for val, w in active_terms) / total_weight if total_weight > 0 else 0.0
    )

    # Value score raw = ((rating + features) / 2) / price (SRS §5.3).
    quality = (rat_raw + feat_raw) / 2.0
    raw_value = quality / price if price > 0 else 0.0

    return {
        "aff_raw": aff_raw,
        "rat_raw": rat_raw,
        "feat_raw": feat_raw,
        "pref_raw": pref_raw,
        "score": round(score_raw, 1),
        "raw_value": raw_value,
        "over_budget": over_budget,
        "matched_prefs": matched_prefs,
        "total_prefs": len(cleaned_prefs),
    }


def score_products(
    products: list[dict[str, Any]],
    *,
    budget: float | None = None,
    preferences: list[str] | None = None,
    weights: dict[str, int] | None = None,
    category_products: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Score products using SRS formulas and assign at most one badge per product (BR-05).

    If `category_products` is provided, category-relative metrics (max feature count
    and max raw value) are computed across the full category, while badges are assigned
    among the returned `products`.
    """
    if not products:
        return []

    prefs = list(preferences or [])
    norm_weights = normalize_weights(weights)
    reference_pool = category_products if category_products else products

    max_feature_count = max(
        (len(p.get("features") or []) for p in reference_pool),
        default=0,
    )

    # Precompute max raw value across the category pool.
    max_raw_value = 0.0
    for ref in reference_pool:
        ref_calc = compute_product_factors(
            ref,
            budget=budget,
            preferences=prefs,
            max_feature_count=max_feature_count,
            weights=norm_weights,
        )
        if ref_calc["raw_value"] > max_raw_value:
            max_raw_value = ref_calc["raw_value"]

    scored_list: list[dict[str, Any]] = []
    for prod in products:
        calc = compute_product_factors(
            prod,
            budget=budget,
            preferences=prefs,
            max_feature_count=max_feature_count,
            weights=norm_weights,
        )
        value_score = (
            round((calc["raw_value"] / max_raw_value) * 100.0, 1)
            if max_raw_value > 0
            else 0.0
        )
        scored_item = dict(prod)
        scored_item["score"] = calc["score"]
        scored_item["breakdown"] = {
            "affordability": round(calc["aff_raw"], 1) if calc["aff_raw"] is not None else None,
            "rating": round(calc["rat_raw"], 1),
            "features": round(calc["feat_raw"], 1),
            "preference": round(calc["pref_raw"], 1) if calc["pref_raw"] is not None else None,
        }
        scored_item["value_score"] = value_score
        scored_item["over_budget"] = calc["over_budget"]
        scored_item["badge"] = None
        scored_list.append(scored_item)

    # Determine badge IDs strictly following BR-01, BR-02, BR-05.
    eligible = sorted(
        (p for p in scored_list if not p["over_budget"]),
        key=lambda p: (-p["score"], p["price"], p["id"]),
    )
    best_choice_id = eligible[0]["id"] if eligible else None

    best_value_pool = sorted(
        scored_list,
        key=lambda p: (-p["value_score"], p["price"], p["id"]),
    )
    best_value_id = best_value_pool[0]["id"] if best_value_pool else None

    lowest_price_pool = sorted(
        scored_list,
        key=lambda p: (p["price"], -p["score"], p["id"]),
    )
    lowest_price_id = lowest_price_pool[0]["id"] if lowest_price_pool else None

    for item in scored_list:
        if item["id"] == best_choice_id:
            item["badge"] = "best_choice"
        elif item["id"] == best_value_id:
            item["badge"] = "best_value"
        elif item["id"] == lowest_price_id:
            item["badge"] = "lowest_price"
        else:
            item["badge"] = None

    return scored_list


def compare_products(
    selected_products: list[dict[str, Any]],
    *,
    category_products: list[dict[str, Any]],
    budget: float | None = None,
    preferences: list[str] | None = None,
    weights: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Build the POST /api/compare response payload."""
    scored = score_products(
        selected_products,
        budget=budget,
        preferences=preferences,
        weights=weights,
        category_products=category_products,
    )

    # Preserve best-first ranking among eligible, then over-budget.
    ranked = sorted(
        scored,
        key=lambda p: (p["over_budget"], -p["score"], p["price"], p["id"]),
    )

    eligible = [p for p in ranked if not p["over_budget"]]
    best_id = eligible[0]["id"] if eligible else None

    cheapest_price = min(p["price"] for p in ranked)
    price_differences = [
        {"id": p["id"], "above_cheapest": int(p["price"] - cheapest_price)}
        for p in ranked
    ]

    return {
        "products": ranked,
        "best_id": best_id,
        "price_differences": price_differences,
    }


def _build_explanation(
    winner: dict[str, Any],
    candidates: list[dict[str, Any]],
    *,
    budget: float | None,
    preferences: list[str],
    max_feature_count: int,
) -> list[str]:
    """Generate factual, plain-language reasons using only stored data & scores (BR-06)."""
    reasons: list[str] = []
    winner_feats = list(winner.get("features") or [])
    winner_feat_lower = {f.strip().lower() for f in winner_feats}

    # Preference match statement.
    cleaned_prefs = [p.strip() for p in preferences if p and p.strip()]
    if cleaned_prefs:
        matched = [p for p in cleaned_prefs if p.lower() in winner_feat_lower]
        if len(matched) == len(cleaned_prefs):
            reasons.append(
                f"Matches all {len(cleaned_prefs)} of your selected preferences ({', '.join(matched)})."
            )
        elif matched:
            reasons.append(
                f"Matches {len(matched)} of {len(cleaned_prefs)} selected preferences ({', '.join(matched)})."
            )
        else:
            reasons.append(
                f"Matches 0 of {len(cleaned_prefs)} selected preferences, but leads overall among eligible options."
            )

    # Budget statement.
    if budget is not None and budget > 0:
        saving_under = int(round(budget - winner["price"]))
        if saving_under == 0:
            reasons.append(
                f"Priced at exactly your {format_inr(budget)} maximum budget (within budget)."
            )
        else:
            reasons.append(
                f"Stays {format_inr(saving_under)} below your {format_inr(budget)} maximum budget."
            )
    else:
        reasons.append("Scored without a budget limit using rating, features, and preferences.")

    # Rating & feature count statement.
    reasons.append(
        f"Has {len(winner_feats)} of {max_feature_count} maximum category features and a {winner['rating']:.1f} / 5 rating."
    )

    # Score & value statement.
    reasons.append(
        f"Achieves a decision score of {winner['score']:.1f} / 100 and a value score of {winner['value_score']:.1f} / 100."
    )

    # BR-03: cheaper eligible product scoring within 5 points of winner.
    close_cheaper = [
        p
        for p in candidates
        if p["id"] != winner["id"]
        and not p["over_budget"]
        and p["price"] < winner["price"]
        and (winner["score"] - p["score"]) <= CLOSE_ALTERNATIVE_POINT_GAP
    ]
    if close_cheaper:
        # Pick the highest-scoring (then cheapest) close cheaper product.
        close_pick = sorted(close_cheaper, key=lambda p: (-p["score"], p["price"]))[0]
        gap = round(winner["score"] - close_pick["score"], 1)
        saving = int(winner["price"] - close_pick["price"])
        reasons.append(
            f"Budget-saving note: {close_pick['name']} ({format_inr(close_pick['price'])}) scores within {gap:.1f} points ({close_pick['score']:.1f} / 100) and saves {format_inr(saving)}."
        )

    return reasons


def recommend_products(
    category_products: list[dict[str, Any]],
    *,
    budget: float | None = None,
    preferences: list[str] | None = None,
    weights: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Build the POST /api/recommend response payload."""
    if not category_products:
        return {
            "best": None,
            "alternatives": [],
            "explanation": ["No products are available in this category yet."],
            "closest": None,
        }

    prefs = list(preferences or [])
    scored = score_products(
        category_products,
        budget=budget,
        preferences=prefs,
        weights=weights,
        category_products=category_products,
    )
    max_feature_count = max(
        (len(p.get("features") or []) for p in category_products),
        default=0,
    )

    within_budget = sorted(
        (p for p in scored if not p["over_budget"]),
        key=lambda p: (-p["score"], p["price"], p["id"]),
    )

    # FR-25: Nothing fits within budget -> return cheapest option as 'closest'.
    if not within_budget:
        cheapest = sorted(scored, key=lambda p: (p["price"], -p["score"], p["id"]))[0]
        extra_needed = int(round(cheapest["price"] - float(budget or 0)))
        explanation = [
            f"No product in this category fits within your {format_inr(budget or 0)} budget.",
            f"The closest option is {cheapest['name']} at {format_inr(cheapest['price'])}, which needs {format_inr(extra_needed)} more.",
        ]
        return {
            "best": None,
            "alternatives": [],
            "explanation": explanation,
            "closest": {
                "product": cheapest,
                "extra_needed": extra_needed,
            },
        }

    best = within_budget[0]
    alternatives = within_budget[1 : 1 + MAX_RECOMMEND_ALTERNATIVES]
    explanation = _build_explanation(
        best,
        scored,
        budget=budget,
        preferences=prefs,
        max_feature_count=max_feature_count,
    )

    # Tie note (BR-02) if runner-up has the exact same score.
    if alternatives and alternatives[0]["score"] == best["score"]:
        alt = alternatives[0]
        if alt["price"] > best["price"]:
            diff = int(alt["price"] - best["price"])
            explanation.append(
                f"Tie-breaker: {best['name']} and {alt['name']} both scored {best['score']:.1f}; {best['name']} won because it costs {format_inr(diff)} less."
            )

    # Mention over-budget higher-scoring option if one exists (helpful transparency).
    over_budget = sorted(
        (p for p in scored if p["over_budget"]),
        key=lambda p: (-p["score"], p["price"]),
    )
    if over_budget and budget is not None:
        excluded = over_budget[0]
        excess = int(round(excluded["price"] - budget))
        explanation.append(
            f"Over-budget option excluded: {excluded['name']} ({format_inr(excluded['price'])}) is {format_inr(excess)} above your budget."
        )

    return {
        "best": best,
        "alternatives": alternatives,
        "explanation": explanation,
        "closest": None,
    }


def compute_effective_weights(
    weights: dict[str, int] | None,
    *,
    has_budget: bool,
    has_preferences: bool,
) -> dict[str, float | None]:
    """Return normalized percentage weights actually applied to the score breakdown."""
    norm = normalize_weights(weights)
    raw: dict[str, float | None] = {
        "affordability": BASE_WEIGHTS["affordability"] * (norm["affordability"] / 3.0) if has_budget else None,
        "rating": BASE_WEIGHTS["rating"] * (norm["rating"] / 3.0),
        "features": BASE_WEIGHTS["features"] * (norm["features"] / 3.0),
        "preference": BASE_WEIGHTS["preference"] * (norm["preference"] / 3.0) if has_preferences else None,
    }
    total = sum(v for v in raw.values() if v is not None)
    if total <= 0:
        return raw
    return {k: (round((v / total) * 100.0, 1) if v is not None else None) for k, v in raw.items()}
