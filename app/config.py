"""Central configuration for the AI Smart Shopping Decision Assistant."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "shopping.db"
SCHEMA_PATH = BASE_DIR / "data" / "schema.sql"

CATEGORIES: tuple[str, ...] = (
    "phones",
    "laptops",
    "headphones",
    "electronics",
    "home_appliances",
    "fashion",
    "accessories",
)

CORE_CATEGORIES: tuple[str, ...] = ("phones", "laptops", "headphones")

CATEGORY_LABELS: dict[str, str] = {
    "phones": "Smartphones (Phones)",
    "laptops": "Laptops",
    "headphones": "Headphones",
    "electronics": "Electronics",
    "home_appliances": "Home Appliances",
    "fashion": "Fashion",
    "accessories": "Accessories",
}

# Canonical selectable feature names per category (consistent with seed data).
CATEGORY_FEATURES: dict[str, list[str]] = {
    "phones": [
        "5G",
        "AMOLED display",
        "Fast charging",
        "Water resistance",
        "Optical stabilisation",
        "NFC",
        "Stereo speakers",
        "Wireless charging",
    ],
    "laptops": [
        "SSD",
        "Backlit keyboard",
        "16 GB memory",
        "Fingerprint reader",
        "Lightweight body",
        "USB-C charging",
        "Full HD IPS",
        "Thunderbolt",
    ],
    "headphones": [
        "Noise cancellation",
        "Wireless",
        "Microphone",
        "Long battery",
        "Water resistance",
        "Fast charge",
        "Multipoint",
        "USB-C",
    ],
    "electronics": [
        "4K / High-res display",
        "Wi-Fi & Bluetooth",
        "Long battery",
        "Water resistance",
        "Fast charging",
        "Voice control",
        "Stereo audio",
        "USB-C",
    ],
    "home_appliances": [
        "Energy efficient",
        "Digital display",
        "Auto shut-off",
        "Low noise",
        "Smart app control",
        "HEPA / Multi-stage filter",
        "Timer mode",
        "Compact design",
    ],
    "fashion": [
        "Breathable fabric",
        "Water resistant",
        "Lightweight",
        "UV protection",
        "Ergonomic fit",
        "Durable stitching",
        "Padded compartment",
        "Machine washable",
    ],
    "accessories": [
        "Fast charging",
        "Compact design",
        "USB-C",
        "Durable build",
        "Multi-device support",
        "Wireless",
        "Backlit",
        "Travel ready",
    ],
}

# Base scoring weights (sum = 100) — SRS Section 5.1.
BASE_WEIGHTS: dict[str, int] = {
    "affordability": 30,
    "rating": 25,
    "features": 25,
    "preference": 20,
}

WEIGHT_KEYS: tuple[str, ...] = ("affordability", "rating", "features", "preference")
DEFAULT_SLIDER: int = 3
MIN_SLIDER: int = 1
MAX_SLIDER: int = 5

# Comparison & validation limits — Shared Contract & SRS Section 7.2.
MIN_COMPARE_ITEMS: int = 2
MAX_COMPARE_ITEMS: int = 4
MIN_CHAT_MESSAGE_LEN: int = 1
MAX_CHAT_MESSAGE_LEN: int = 500
MAX_SEARCH_QUERY_LEN: int = 100
MAX_BUDGET_AMOUNT: float = 10_000_000.0
MAX_PRODUCT_NAME_LEN: int = 120
MAX_BRAND_LEN: int = 80
MAX_DESCRIPTION_LEN: int = 600
MAX_URL_LEN: int = 500
SORT_OPTIONS: tuple[str, ...] = ("default", "price_asc", "price_desc", "name_asc", "rating_desc")
MAX_REQUEST_BYTES: int = 64 * 1024  # 64 KB -> triggers HTTP 413 too_large
CLOSE_ALTERNATIVE_POINT_GAP: float = 5.0  # BR-03
MAX_RECOMMEND_ALTERNATIVES: int = 2  # FR-24

HISTORY_TYPES: tuple[str, ...] = ("comparison", "recommendation")

SAMPLE_DATA_NOTICE = "Sample data, not live prices."


class Config:
    """Default Flask configuration (debug strictly off by default)."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "smartcart-local-dev-key-change-in-prod")
    DATABASE_PATH = os.environ.get("SMARTCART_DB_PATH", str(DEFAULT_DB_PATH))
    DEBUG = False
    TESTING = False
    MAX_CONTENT_LENGTH = MAX_REQUEST_BYTES
    JSON_SORT_KEYS = False
