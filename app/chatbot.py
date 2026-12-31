"""Rule-based shopping assistant chatbot (no external AI API).

Supports intents:
- best_budget: best product within a budget (extracts category + amount like 25000, 25,000, 25k)
- better_value: highest value-per-rupee product (among compared IDs or category)
- expensive_vs_affordable: compares price gap, score gap, and trade-off advice
- better_features: compares feature counts and lists feature differences
- fallback: explains supported questions with clickable suggestions
"""

from __future__ import annotations

import re
from typing import Any

from app.config import CATEGORY_LABELS
from app.scoring import format_inr, recommend_products, score_products

DEFAULT_SUGGESTIONS: list[str] = [
    "Best phone under 25k?",
    "Which one gives better value?",
    "Is the costly one worth it?",
    "Which laptop has more features?",
]

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "phones": ("phone", "phones", "smartphone", "smartphones", "mobile", "mobiles", "handset"),
    "laptops": ("laptop", "laptops", "notebook", "notebooks", "ultrabook", "computer"),
    "headphones": (
        "headphone",
        "headphones",
        "earphone",
        "earphones",
        "earbud",
        "earbuds",
        "headset",
        "anc",
        "audio",
    ),
    "electronics": (
        "electronics",
        "electronic",
        "tv",
        "television",
        "smart tv",
        "tablet",
        "smartwatch",
        "watch",
        "speaker",
        "bluetooth speaker",
        "camera",
        "action camera",
    ),
    "home_appliances": (
        "appliance",
        "appliances",
        "home appliance",
        "home appliances",
        "purifier",
        "air purifier",
        "vacuum",
        "robot vacuum",
        "microwave",
        "oven",
        "air fryer",
        "mixer",
        "grinder",
    ),
    "fashion": (
        "fashion",
        "shoe",
        "shoes",
        "sneaker",
        "sneakers",
        "backpack",
        "bag",
        "blazer",
        "jacket",
        "sunglasses",
        "clothing",
        "wear",
    ),
    "accessories": (
        "accessory",
        "accessories",
        "charger",
        "gan charger",
        "keyboard",
        "mechanical keyboard",
        "power bank",
        "powerbank",
        "sleeve",
        "laptop sleeve",
        "hub",
        "usb hub",
        "adapter",
    ),
}

INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "better_value": (
        "value",
        "worth the money",
        "value for money",
        "bang for buck",
        "price to performance",
        "best deal",
        "per rupee",
        "money worth",
        "better deal",
    ),
    "expensive_vs_affordable": (
        "expensive",
        "costly",
        "pricey",
        "worth it",
        "worth paying",
        "pay extra",
        "pay more",
        "spend more",
        "cheaper vs",
        "affordable vs",
        "expensive vs",
        "expensive or",
        "affordable or",
        "should i buy the costly",
        "should i spend",
        "save money",
    ),
    "better_features": (
        "more features",
        "better features",
        "feature difference",
        "feature comparison",
        "features",
        "specs",
        "specifications",
        "most features",
        "highest features",
        "feature-rich",
        "extra features",
    ),
    "best_budget": (
        "best",
        "recommend",
        "suggest",
        "which",
        "top",
        "under",
        "below",
        "within",
        "budget",
        "buy",
        "pick",
        "good",
        "ideal",
        "suitable",
        "fit",
    ),
}


def parse_amount(text: str) -> float | None:
    """Extract an INR amount from formats like '25000', '25,000', '25k', '1.2L', '₹30,000'."""
    lower = text.lower()

    # Check lakh notation first (e.g., 1l, 1.2 lakh).
    lakh_match = re.search(r"(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs)\b", lower)
    if lakh_match:
        return float(lakh_match.group(1)) * 100_000.0

    # Check 'k' notation (e.g., 25k, 25.5k, ₹30k).
    k_match = re.search(r"(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*k\b", lower)
    if k_match:
        val = float(k_match.group(1)) * 1000.0
        if val > 0:
            return val

    # Check comma-grouped or plain numbers >= 3 digits (e.g., 25,000, 1,20,000, 25000, 3499).
    num_match = re.search(r"(?:₹|rs\.?\s*)?(\d{1,3}(?:,\d{2,3})+|\d{3,8})(?:\.\d+)?\b", lower)
    if num_match:
        raw = num_match.group(1).replace(",", "")
        try:
            val = float(raw)
        except ValueError:
            return None
        if val >= 100:
            return val

    return None


def _cat_noun(category: str | None) -> tuple[str, str]:
    """Return (singular_or_display, verb_has/have) phrasing for suggestion chips."""
    mapping = {
        "phones": ("phone", "has"),
        "laptops": ("laptop", "has"),
        "headphones": ("headphones", "have"),
        "electronics": ("electronics", "have"),
        "home_appliances": ("home appliance", "has"),
        "fashion": ("fashion item", "has"),
        "accessories": ("accessory", "has"),
    }
    if category in mapping:
        return mapping[category]
    return ("product", "has")


def _cat_value_question(category: str | None) -> str:
    noun, has_verb = _cat_noun(category)
    gives_verb = "give" if has_verb == "have" else "gives"
    return f"Which {noun} {gives_verb} better value?"


def _cat_features_question(category: str | None) -> str:
    noun, has_verb = _cat_noun(category)
    return f"Which {noun} {has_verb} more features?"


def detect_category(text: str, context_category: str | None = None) -> str | None:
    """Find product category mentioned in the message (supports multi-word phrases)."""
    lower = text.lower()
    tokens = re.findall(r"[a-z0-9]+", lower)
    token_set = set(tokens)
    for category, words in CATEGORY_KEYWORDS.items():
        for w in words:
            if " " in w:
                if w in lower:
                    return category
            elif w in token_set:
                return category
    return context_category


def detect_intent(text: str) -> str:
    """Classify user query into one of the four supported intents or 'unknown'."""
    lower = text.lower()

    # Check explicit phrase matches in specificity order.
    if any(kw in lower for kw in INTENT_KEYWORDS["expensive_vs_affordable"]):
        return "expensive_vs_affordable"

    if any(kw in lower for kw in INTENT_KEYWORDS["better_value"]):
        return "better_value"

    if any(kw in lower for kw in INTENT_KEYWORDS["better_features"]):
        return "better_features"

    has_budget_word = any(kw in lower for kw in INTENT_KEYWORDS["best_budget"])
    has_amount = parse_amount(lower) is not None
    has_category = detect_category(lower, None) is not None
    if (has_budget_word and (has_amount or has_category)) or (has_amount and has_category):
        return "best_budget"
    if has_budget_word and ("budget" in lower or "under" in lower or "recommend" in lower):
        return "best_budget"

    return "unknown"


def _resolve_compared_or_category(
    *,
    message: str,
    context: dict[str, Any],
    all_products: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str | None, bool]:
    """Return (focus_products, category_pool, category, from_ids)."""
    ctx_ids: list[int] = list(context.get("ids") or [])
    by_id = {p["id"]: p for p in all_products}

    # Check if user explicitly named a different category in the message.
    msg_cat = detect_category(message, None)

    if ctx_ids and not msg_cat:
        selected = [by_id[pid] for pid in ctx_ids if pid in by_id]
        if selected:
            cat = selected[0]["category"]
            same_cat = [p for p in selected if p["category"] == cat]
            cat_pool = [p for p in all_products if p["category"] == cat]
            return same_cat, cat_pool, cat, True

    category = msg_cat or context.get("category")
    if category:
        cat_pool = [p for p in all_products if p["category"] == category]
        return cat_pool, cat_pool, category, False

    return [], [], None, False


def respond_to_message(
    message: str,
    context: dict[str, Any] | None,
    all_products: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate a chatbot response dict: {reply, product_ids, suggestions, intent, history_entry}."""
    ctx = context or {}
    ctx_budget = ctx.get("budget")
    ctx_prefs: list[str] = list(ctx.get("preferences") or [])

    intent = detect_intent(message)
    parsed_amount = parse_amount(message)
    budget = parsed_amount if parsed_amount is not None else ctx_budget

    # Intent 1: Best product for budget.
    if intent == "best_budget":
        category = detect_category(message, ctx.get("category"))
        if not category and not budget:
            return {
                "reply": (
                    "I can recommend the best match! Tell me which category "
                    "(phones, laptops, headphones, electronics, home appliances, fashion, or accessories) "
                    "and your budget (for example, 'Best phone under 25k')."
                ),
                "product_ids": [],
                "suggestions": [
                    "Best phone under 25k?",
                    "Best laptop under 55,000?",
                    "Best headphones under 8k?",
                ],
                "intent": intent,
                "history_entry": None,
            }
        if not category:
            return {
                "reply": (
                    f"Got your budget of {format_inr(budget)}. Which category are you shopping for: "
                    "phones, laptops, headphones, electronics, home appliances, fashion, or accessories?"
                ),
                "product_ids": [],
                "suggestions": [
                    f"Best phone under {format_inr(budget)}",
                    f"Best laptop under {format_inr(budget)}",
                    f"Best headphones under {format_inr(budget)}",
                ],
                "intent": intent,
                "history_entry": None,
            }
        if budget is None:
            noun, _ = _cat_noun(category)
            example_budget = (
                "25k" if category == "phones"
                else "55,000" if category == "laptops"
                else "8k" if category == "headphones"
                else "10k"
            )
            return {
                "reply": (
                    f"Sure! What is your maximum budget in ₹ for {CATEGORY_LABELS.get(category, category).lower()}? "
                    f"(For example: 'Best {noun} under {example_budget}')"
                ),
                "product_ids": [],
                "suggestions": [
                    f"Best {noun} under {example_budget}?",
                    _cat_value_question(category),
                ],
                "intent": intent,
                "history_entry": None,
            }

        cat_pool = [p for p in all_products if p["category"] == category]
        valid_prefs = ctx_prefs if ctx.get("category") == category else []
        rec = recommend_products(cat_pool, budget=budget, preferences=valid_prefs)

        if rec["best"] is None:
            closest = rec["closest"]
            if closest:
                cp = closest["product"]
                noun, _ = _cat_noun(category)
                reply = (
                    f"No {CATEGORY_LABELS.get(category, category).lower()} fit within {format_inr(budget)}. "
                    f"The closest option is {cp['name']} ({format_inr(cp['price'])}), which needs "
                    f"{format_inr(closest['extra_needed'])} more."
                )
                return {
                    "reply": reply,
                    "product_ids": [cp["id"]],
                    "suggestions": [
                        f"Best {noun} under {int(cp['price'])}",
                        _cat_value_question(category),
                    ],
                    "intent": intent,
                    "history_entry": {
                        "type": "recommendation",
                        "summary": f"Chat: no {category} under {format_inr(budget)}; closest {cp['name']}",
                        "product_ids": [cp["id"]],
                        "request": {"category": category, "budget": budget, "preferences": valid_prefs},
                    },
                }
            return {
                "reply": f"No products were found in {category}.",
                "product_ids": [],
                "suggestions": DEFAULT_SUGGESTIONS,
                "intent": intent,
                "history_entry": None,
            }

        best = rec["best"]
        reasons_text = " ".join(rec["explanation"][:3])
        reply = (
            f"Under {format_inr(budget)}, {best['name']} ({best['brand']}, {format_inr(best['price'])}) "
            f"is your best match with a decision score of {best['score']:.1f} / 100 and a value score of "
            f"{best['value_score']:.1f} / 100. {reasons_text}"
        )
        ids = [best["id"]] + [alt["id"] for alt in rec["alternatives"][:1]]
        return {
            "reply": reply,
            "product_ids": ids,
            "suggestions": [
                "Which one gives better value?",
                "Is the costly one worth it?",
                _cat_features_question(category),
            ],
            "intent": intent,
            "history_entry": {
                "type": "recommendation",
                "summary": f"Chat: {best['name']} recommended under {format_inr(budget)}",
                "product_ids": [best["id"]],
                "request": {"category": category, "budget": budget, "preferences": valid_prefs},
            },
        }

    # Intent 2: Better value.
    if intent == "better_value":
        focus, cat_pool, category, from_ids = _resolve_compared_or_category(
            message=message, context=ctx, all_products=all_products
        )
        if not focus:
            return {
                "reply": (
                    "Which category or compared products should I check for value? "
                    "You can select products to compare or ask 'Which phone gives better value?'."
                ),
                "product_ids": [],
                "suggestions": [
                    "Which phone gives better value?",
                    "Which laptop gives better value?",
                    "Which headphones give better value?",
                ],
                "intent": intent,
                "history_entry": None,
            }

        valid_prefs = ctx_prefs if ctx.get("category") == category else []
        scored = score_products(
            focus, budget=budget, preferences=valid_prefs, category_products=cat_pool
        )
        ranked = sorted(scored, key=lambda p: (-p["value_score"], p["price"], p["id"]))
        top = ranked[0]
        if len(ranked) >= 2:
            second = ranked[1]
            price_diff = int(second["price"] - top["price"])
            if price_diff > 0:
                compare_note = (
                    f"It costs {format_inr(price_diff)} less than {second['name']} "
                    f"(value score {second['value_score']:.1f} / 100)."
                )
            elif price_diff < 0:
                compare_note = (
                    f"It costs {format_inr(abs(price_diff))} more than {second['name']} "
                    f"(value score {second['value_score']:.1f} / 100), but gives more quality per rupee."
                )
            else:
                compare_note = (
                    f"It costs the same as {second['name']} (value score {second['value_score']:.1f} / 100)."
                )
            ids = [top["id"], second["id"]]
        else:
            compare_note = ""
            ids = [top["id"]]

        scope_label = "your compared products" if from_ids else CATEGORY_LABELS.get(category or "", "this category")
        reply = (
            f"{top['name']} ({format_inr(top['price'])}) offers the best value in {scope_label} "
            f"with a value score of {top['value_score']:.1f} / 100, a {top['rating']:.1f} / 5 rating, "
            f"and {len(top['features'])} features. {compare_note}".strip()
        )
        return {
            "reply": reply,
            "product_ids": ids,
            "suggestions": [
                "Is the costly one worth it?",
                _cat_features_question(category),
            ],
            "intent": intent,
            "history_entry": None,
        }

    # Intent 3: Expensive vs affordable.
    if intent == "expensive_vs_affordable":
        focus, cat_pool, category, from_ids = _resolve_compared_or_category(
            message=message, context=ctx, all_products=all_products
        )
        if not focus or len(focus) < 2:
            if not category:
                return {
                    "reply": (
                        "Add at least two products to Compare or name a category "
                        "(e.g., 'Is the costly phone worth it?') so I can compare the price and score gap."
                    ),
                    "product_ids": [],
                    "suggestions": [
                        "Is the costly phone worth it?",
                        "Is the costly laptop worth it?",
                        "Best phone under 25k?",
                    ],
                    "intent": intent,
                    "history_entry": None,
                }
            # Fallback to category pool if fewer than 2 selected.
            focus = cat_pool
            if len(focus) < 2:
                return {
                    "reply": (
                        f"I need at least two products in {CATEGORY_LABELS.get(category, category)} "
                        "to compare an expensive option against an affordable one. "
                        "Add products in Manage or try another category."
                    ),
                    "product_ids": [focus[0]["id"]] if focus else [],
                    "suggestions": DEFAULT_SUGGESTIONS,
                    "intent": intent,
                    "history_entry": None,
                }

        valid_prefs = ctx_prefs if ctx.get("category") == category else []
        scored = score_products(
            focus, budget=budget, preferences=valid_prefs, category_products=cat_pool
        )
        # If from compare tray use those; otherwise compare the top-scored affordable vs pricier option.
        if from_ids and len(scored) >= 2:
            ordered_price = sorted(scored, key=lambda p: (p["price"], p["id"]))
            affordable = ordered_price[0]
            expensive = ordered_price[-1]
        else:
            ordered_score = sorted(scored, key=lambda p: (-p["score"], p["price"]))
            expensive = max(ordered_score[: min(4, len(ordered_score))], key=lambda p: p["price"])
            cheaper_options = [p for p in scored if p["price"] < expensive["price"]]
            affordable = (
                sorted(cheaper_options, key=lambda p: (-p["score"], p["price"]))[0]
                if cheaper_options
                else scored[0]
            )

        price_gap = int(expensive["price"] - affordable["price"])
        score_gap = round(expensive["score"] - affordable["score"], 1)

        if budget is not None and expensive["price"] > budget:
            advice = (
                f"{expensive['name']} is {format_inr(int(expensive['price'] - budget))} over your "
                f"{format_inr(budget)} budget, so the affordable {affordable['name']} is the safer choice."
            )
        elif score_gap <= 5.0 and price_gap > 0:
            advice = (
                f"The affordable {affordable['name']} scores within {abs(score_gap):.1f} points "
                f"({affordable['score']:.1f} vs {expensive['score']:.1f}) and saves {format_inr(price_gap)} — "
                "it is the smarter spend for most shoppers."
            )
        elif score_gap > 5.0 and price_gap > 0:
            advice = (
                f"{expensive['name']} scores {score_gap:.1f} points higher ({expensive['score']:.1f} vs "
                f"{affordable['score']:.1f}) for {format_inr(price_gap)} more. Worth it if you want the extra features "
                "and higher rating; otherwise pick the affordable option to save."
            )
        else:
            advice = (
                f"{affordable['name']} matches or beats {expensive['name']} on decision score "
                f"({affordable['score']:.1f} vs {expensive['score']:.1f}) while costing {format_inr(price_gap)} less."
            )

        reply = (
            f"Comparing {expensive['name']} ({format_inr(expensive['price'])}, score {expensive['score']:.1f}) "
            f"vs {affordable['name']} ({format_inr(affordable['price'])}, score {affordable['score']:.1f}): "
            f"price gap is {format_inr(price_gap)} and score gap is {score_gap:+.1f}. {advice}"
        )
        return {
            "reply": reply,
            "product_ids": [expensive["id"], affordable["id"]],
            "suggestions": [
                "Which one gives better value?",
                "Which has more features?",
            ],
            "intent": intent,
            "history_entry": None,
        }

    # Intent 4: Better features.
    if intent == "better_features":
        focus, cat_pool, category, from_ids = _resolve_compared_or_category(
            message=message, context=ctx, all_products=all_products
        )
        if not focus:
            return {
                "reply": (
                    "Which category or products would you like me to compare by features? "
                    "Try asking 'Which laptop has more features?' or add two products to Compare."
                ),
                "product_ids": [],
                "suggestions": [
                    "Which laptop has more features?",
                    "Which phone has more features?",
                    "Which headphones have more features?",
                ],
                "intent": intent,
                "history_entry": None,
            }

        ranked = sorted(focus, key=lambda p: (-len(p["features"]), -p["rating"], p["price"]))
        top = ranked[0]
        if len(ranked) >= 2:
            other = ranked[1]
            top_set = set(top["features"])
            other_set = set(other["features"])
            only_top = [f for f in top["features"] if f not in other_set]
            extra_text = (
                f"Compared with {other['name']} ({len(other['features'])} features), "
                f"{top['name']} adds: {', '.join(only_top)}."
                if only_top
                else f"It ties {other['name']} with {len(other['features'])} features."
            )
            ids = [top["id"], other["id"]]
        else:
            extra_text = ""
            ids = [top["id"]]

        reply = (
            f"{top['name']} ({format_inr(top['price'])}) has the most features ({len(top['features'])}): "
            f"{', '.join(top['features'])}. {extra_text}".strip()
        )
        return {
            "reply": reply,
            "product_ids": ids,
            "suggestions": [
                "Which one gives better value?",
                "Is the costly one worth it?",
            ],
            "intent": intent,
            "history_entry": None,
        }

    # Unknown intent fallback (FR-37).
    return {
        "reply": (
            "I can help you pick the best product for your budget, compare value per rupee, "
            "weigh an expensive vs affordable choice, or check which option has more features. "
            "Try one of the suggested questions below."
        ),
        "product_ids": [],
        "suggestions": DEFAULT_SUGGESTIONS,
        "intent": "unknown",
        "history_entry": None,
    }
