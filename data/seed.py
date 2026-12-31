"""Repeatable, idempotent seed script for SmartCart AI sample catalogue.

Loads 44 fictional sample products across 7 categories:
- phones (8), laptops (8), headphones (8) — core SRS categories (min 8 each)
- electronics (5), home_appliances (5), fashion (5), accessories (5)
All records are marked with is_sample = 1 and validated before insertion.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

# Allow running directly as `python data/seed.py` from project root.
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import CATEGORY_FEATURES, CORE_CATEGORIES, DEFAULT_DB_PATH, SCHEMA_PATH  # noqa: E402
from app.database import migrate_db  # noqa: E402

SAMPLE_PRODUCTS: list[dict[str, Any]] = [
    # ---------- PHONES (8) ----------
    # Note: Apex Lite 5G (id 1) & Nova One 5G (id 2) match SRS §5.5 worked example
    # when budget=30000 and preferences=['5G', 'AMOLED display', 'Optical stabilisation'].
    {
        "name": "Apex Lite 5G",
        "category": "phones",
        "brand": "Apex Mobile",
        "price": 20000,
        "rating": 4.4,
        "features": [
            "5G",
            "AMOLED display",
            "Fast charging",
            "Water resistance",
            "Stereo speakers",
            "NFC",
        ],
        "specs": {
            "Display": "6.5\" FHD+ AMOLED, 120 Hz",
            "Processor": "Octa-core 2.4 GHz (5G)",
            "Memory / Storage": "8 GB / 128 GB",
            "Battery": "5000 mAh, 45W wired",
            "Camera": "50 MP main + 8 MP ultrawide",
            "Protection": "IP64 splash resistant",
        },
        "pros": [
            "Strong value per rupee in mid-range",
            "Bright 120 Hz AMOLED screen",
            "Includes stereo speakers and NFC",
        ],
        "cons": [
            "No optical image stabilisation",
            "No wireless charging",
        ],
        "is_sample": 1,
    },
    {
        "name": "Nova One 5G",
        "category": "phones",
        "brand": "NovaTech",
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
        "specs": {
            "Display": "6.67\" FHD+ AMOLED, 120 Hz",
            "Processor": "Octa-core 3.0 GHz (5G)",
            "Memory / Storage": "8 GB / 256 GB",
            "Battery": "5000 mAh, 67W wired + 15W wireless",
            "Camera": "50 MP OIS + 12 MP ultrawide",
            "Protection": "IP67 water resistant",
        },
        "pros": [
            "All 8 category features included",
            "Optical stabilisation for steady photos",
            "High 4.7 / 5 customer rating",
        ],
        "cons": [
            "Costs ₹8,000 more than Apex Lite 5G",
            "Slightly heavier glass body",
        ],
        "is_sample": 1,
    },
    {
        "name": "Pulse Essential",
        "category": "phones",
        "brand": "Pulse",
        "price": 14500,
        "rating": 4.1,
        "features": [
            "5G",
            "Fast charging",
            "Water resistance",
            "Stereo speakers",
        ],
        "specs": {
            "Display": "6.6\" FHD+ LCD, 90 Hz",
            "Processor": "Octa-core 2.2 GHz (5G)",
            "Memory / Storage": "6 GB / 128 GB",
            "Battery": "5500 mAh, 33W wired",
            "Camera": "50 MP main + 2 MP depth",
            "Protection": "IP54 splash resistant",
        },
        "pros": [
            "Very affordable 5G entry price",
            "Large 5500 mAh battery",
            "Includes stereo speakers",
        ],
        "cons": [
            "Uses LCD instead of AMOLED",
            "No NFC or optical stabilisation",
        ],
        "is_sample": 1,
    },
    {
        "name": "Zenith Pro Max",
        "category": "phones",
        "brand": "Zenith",
        "price": 42000,
        "rating": 4.8,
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
        "specs": {
            "Display": "6.78\" LTPO AMOLED, 120 Hz",
            "Processor": "Flagship 3.2 GHz (5G)",
            "Memory / Storage": "12 GB / 256 GB",
            "Battery": "5200 mAh, 80W wired + 30W wireless",
            "Camera": "50 MP OIS + 50 MP telephoto",
            "Protection": "IP68 water resistant",
        },
        "pros": [
            "Highest rating in Phones (4.8 / 5)",
            "All 8 features plus telephoto lens",
            "IP68 build with LTPO display",
        ],
        "cons": [
            "High price above typical ₹30,000 budgets",
            "Lower value score per rupee",
        ],
        "is_sample": 1,
    },
    {
        "name": "Orbit Core 5G",
        "category": "phones",
        "brand": "Orbit",
        "price": 17999,
        "rating": 4.2,
        "features": [
            "5G",
            "AMOLED display",
            "Fast charging",
            "Stereo speakers",
            "NFC",
        ],
        "specs": {
            "Display": "6.43\" FHD+ AMOLED, 90 Hz",
            "Processor": "Octa-core 2.3 GHz (5G)",
            "Memory / Storage": "6 GB / 128 GB",
            "Battery": "4800 mAh, 44W wired",
            "Camera": "48 MP main + 8 MP ultrawide",
            "Protection": "Splash coating only",
        },
        "pros": [
            "AMOLED display under ₹18,000",
            "Compact comfortable size",
        ],
        "cons": [
            "No water resistance rating",
            "No optical stabilisation",
        ],
        "is_sample": 1,
    },
    {
        "name": "Breeze Mini",
        "category": "phones",
        "brand": "Breeze",
        "price": 11499,
        "rating": 3.9,
        "features": [
            "5G",
            "Fast charging",
            "Stereo speakers",
        ],
        "specs": {
            "Display": "6.5\" HD+ LCD, 90 Hz",
            "Processor": "Octa-core 2.0 GHz (5G)",
            "Memory / Storage": "4 GB / 64 GB",
            "Battery": "5000 mAh, 25W wired",
            "Camera": "50 MP main",
            "Protection": "Standard plastic frame",
        },
        "pros": [
            "Lowest price phone in catalogue",
            "5G connectivity for basic users",
        ],
        "cons": [
            "HD+ LCD resolution only",
            "Only 4 GB memory and 64 GB storage",
        ],
        "is_sample": 1,
    },
    {
        "name": "Kestrel Edge",
        "category": "phones",
        "brand": "Kestrel",
        "price": 24999,
        "rating": 4.5,
        "features": [
            "5G",
            "AMOLED display",
            "Fast charging",
            "Water resistance",
            "Optical stabilisation",
            "NFC",
            "Stereo speakers",
        ],
        "specs": {
            "Display": "6.6\" FHD+ AMOLED, 120 Hz",
            "Processor": "Octa-core 2.8 GHz (5G)",
            "Memory / Storage": "8 GB / 256 GB",
            "Battery": "5000 mAh, 65W wired",
            "Camera": "50 MP OIS + 8 MP ultrawide",
            "Protection": "IP65 dust and water resistant",
        },
        "pros": [
            "Balanced ₹24,999 price with OIS",
            "Includes 7 of 8 category features",
        ],
        "cons": [
            "No wireless charging",
            "Average ultrawide sharpness",
        ],
        "is_sample": 1,
    },
    {
        "name": "Crest Neo 5G",
        "category": "phones",
        "brand": "Crest",
        "price": 33500,
        "rating": 4.6,
        "features": [
            "5G",
            "AMOLED display",
            "Fast charging",
            "Water resistance",
            "Optical stabilisation",
            "NFC",
            "Wireless charging",
        ],
        "specs": {
            "Display": "6.7\" 1.5K AMOLED, 120 Hz",
            "Processor": "Octa-core 3.0 GHz (5G)",
            "Memory / Storage": "12 GB / 256 GB",
            "Battery": "5100 mAh, 67W wired + 15W wireless",
            "Camera": "64 MP OIS + 12 MP ultrawide",
            "Protection": "IP67 water resistant",
        },
        "pros": [
            "Crisp 1.5K display with 12 GB RAM",
            "Includes wireless charging and OIS",
        ],
        "cons": [
            "Single speaker setup",
            "Costs more than Nova One 5G with fewer features",
        ],
        "is_sample": 1,
    },
    # ---------- LAPTOPS (8) ----------
    {
        "name": "SwiftBook 14",
        "category": "laptops",
        "brand": "Swift",
        "price": 48000,
        "rating": 4.5,
        "features": [
            "SSD",
            "Backlit keyboard",
            "16 GB memory",
            "Lightweight body",
            "USB-C charging",
            "Full HD IPS",
        ],
        "specs": {
            "Display": "14\" FHD IPS, anti-glare",
            "Processor": "Core i5 13th Gen class",
            "Memory / Storage": "16 GB / 512 GB NVMe SSD",
            "Weight": "1.22 kg",
            "Battery": "Up to 10 hours, 65W USB-C",
            "Ports": "2× USB-C, 2× USB-A, HDMI",
        },
        "pros": [
            "1.22 kg portable metal body",
            "16 GB RAM and USB-C charging",
        ],
        "cons": [
            "No fingerprint reader",
            "No Thunderbolt port",
        ],
        "is_sample": 1,
    },
    {
        "name": "WorkMate Pro 15",
        "category": "laptops",
        "brand": "WorkMate",
        "price": 56000,
        "rating": 4.7,
        "features": [
            "SSD",
            "Backlit keyboard",
            "16 GB memory",
            "Fingerprint reader",
            "Lightweight body",
            "USB-C charging",
            "Full HD IPS",
        ],
        "specs": {
            "Display": "15.6\" FHD IPS, 300 nits",
            "Processor": "Core i5 H-series class",
            "Memory / Storage": "16 GB / 512 GB NVMe SSD",
            "Weight": "1.48 kg",
            "Battery": "Up to 11 hours, 65W USB-C",
            "Ports": "2× USB-C, 2× USB-A, HDMI, SD",
        },
        "pros": [
            "Strong all-rounder with fingerprint reader",
            "Quiet dual-fan cooling",
            "High 4.7 / 5 rating",
        ],
        "cons": [
            "No Thunderbolt support",
            "Costs ₹8,000 more than SwiftBook 14",
        ],
        "is_sample": 1,
    },
    {
        "name": "ValueNote 14",
        "category": "laptops",
        "brand": "ValueNote",
        "price": 34990,
        "rating": 4.0,
        "features": [
            "SSD",
            "Full HD IPS",
        ],
        "specs": {
            "Display": "14\" FHD IPS, 250 nits",
            "Processor": "Core i3 class",
            "Memory / Storage": "8 GB / 512 GB SSD",
            "Weight": "1.65 kg",
            "Battery": "Up to 7 hours, barrel charger",
            "Ports": "1× USB-C (data), 2× USB-A, HDMI",
        },
        "pros": [
            "Lowest price laptop in catalogue",
            "Fast 512 GB SSD boot speed",
        ],
        "cons": [
            "Only 8 GB RAM and no backlit keyboard",
            "No USB-C charging",
        ],
        "is_sample": 1,
    },
    {
        "name": "StudioBook Ultra",
        "category": "laptops",
        "brand": "Studio",
        "price": 78000,
        "rating": 4.8,
        "features": [
            "SSD",
            "Backlit keyboard",
            "16 GB memory",
            "Fingerprint reader",
            "Lightweight body",
            "USB-C charging",
            "Full HD IPS",
            "Thunderbolt",
        ],
        "specs": {
            "Display": "14.5\" 2.5K IPS, 100% sRGB",
            "Processor": "Core i7 H-series class",
            "Memory / Storage": "16 GB / 1 TB NVMe SSD",
            "Weight": "1.30 kg",
            "Battery": "Up to 13 hours, 100W USB-C",
            "Ports": "2× Thunderbolt 4, USB-A, HDMI",
        },
        "pros": [
            "All 8 laptop features including Thunderbolt",
            "1 TB SSD with colour-accurate screen",
        ],
        "cons": [
            "High price for everyday study or office work",
        ],
        "is_sample": 1,
    },
    {
        "name": "AeroTab 13",
        "category": "laptops",
        "brand": "Aero",
        "price": 62500,
        "rating": 4.6,
        "features": [
            "SSD",
            "Backlit keyboard",
            "16 GB memory",
            "Fingerprint reader",
            "Lightweight body",
            "USB-C charging",
            "Thunderbolt",
        ],
        "specs": {
            "Display": "13.3\" FHD+ OLED, 400 nits",
            "Processor": "Core i5 Evo-class",
            "Memory / Storage": "16 GB / 512 GB NVMe SSD",
            "Weight": "1.08 kg",
            "Battery": "Up to 12 hours, 65W USB-C",
            "Ports": "2× Thunderbolt 4, 1× USB-A",
        },
        "pros": [
            "Ultra-light 1.08 kg chassis",
            "Thunderbolt 4 and fingerprint login",
        ],
        "cons": [
            "Compact screen and no full-size HDMI",
        ],
        "is_sample": 1,
    },
    {
        "name": "CampusMate 15",
        "category": "laptops",
        "brand": "Campus",
        "price": 41500,
        "rating": 4.2,
        "features": [
            "SSD",
            "Backlit keyboard",
            "Full HD IPS",
            "USB-C charging",
        ],
        "specs": {
            "Display": "15.6\" FHD IPS, 250 nits",
            "Processor": "Ryzen 5 class",
            "Memory / Storage": "8 GB / 512 GB SSD",
            "Weight": "1.62 kg",
            "Battery": "Up to 8.5 hours, 65W USB-C",
            "Ports": "1× USB-C, 2× USB-A, HDMI",
        },
        "pros": [
            "Backlit keyboard and USB-C charging near ₹40,000",
            "Comfortable 15.6\" screen for students",
        ],
        "cons": [
            "8 GB memory only",
            "No fingerprint reader",
        ],
        "is_sample": 1,
    },
    {
        "name": "ProSlate 14",
        "category": "laptops",
        "brand": "ProSlate",
        "price": 51990,
        "rating": 4.4,
        "features": [
            "SSD",
            "Backlit keyboard",
            "16 GB memory",
            "Fingerprint reader",
            "Full HD IPS",
        ],
        "specs": {
            "Display": "14\" FHD IPS, 300 nits",
            "Processor": "Ryzen 5 U-series class",
            "Memory / Storage": "16 GB / 512 GB SSD",
            "Weight": "1.52 kg",
            "Battery": "Up to 9 hours, barrel charger",
            "Ports": "2× USB-C (data), 2× USB-A, HDMI",
        },
        "pros": [
            "Includes 16 GB RAM and fingerprint reader",
            "Good typing comfort for long documents",
        ],
        "cons": [
            "No USB-C power delivery charging",
            "Slightly heavier than SwiftBook 14",
        ],
        "is_sample": 1,
    },
    {
        "name": "CrestBook X1",
        "category": "laptops",
        "brand": "Crest",
        "price": 69990,
        "rating": 4.7,
        "features": [
            "SSD",
            "Backlit keyboard",
            "16 GB memory",
            "Fingerprint reader",
            "Lightweight body",
            "USB-C charging",
            "Full HD IPS",
            "Thunderbolt",
        ],
        "specs": {
            "Display": "14\" FHD+ IPS, 400 nits",
            "Processor": "Core i7 Evo-class",
            "Memory / Storage": "16 GB / 512 GB NVMe SSD",
            "Weight": "1.24 kg",
            "Battery": "Up to 12 hours, 65W USB-C",
            "Ports": "2× Thunderbolt 4, 2× USB-A, HDMI",
        },
        "pros": [
            "All 8 features for ₹8,010 less than StudioBook Ultra",
            "Solid battery life and bright 400-nit screen",
        ],
        "cons": [
            "512 GB storage instead of 1 TB",
        ],
        "is_sample": 1,
    },
    # ---------- HEADPHONES (8) ----------
    {
        "name": "QuietWave ANC",
        "category": "headphones",
        "brand": "QuietWave",
        "price": 7999,
        "rating": 4.6,
        "features": [
            "Noise cancellation",
            "Wireless",
            "Microphone",
            "Long battery",
            "Fast charge",
            "USB-C",
        ],
        "specs": {
            "Type": "Over-ear wireless",
            "Battery Life": "40 hours (ANC off) / 30 hours (ANC on)",
            "Drivers": "40 mm dynamic",
            "Charging": "USB-C fast charge (10 min = 4 hrs)",
            "Weight": "250 g",
        },
        "pros": [
            "Strong active noise cancellation",
            "Long 40-hour battery with fast charge",
        ],
        "cons": [
            "No water resistance rating",
            "No dual-device multipoint",
        ],
        "is_sample": 1,
    },
    {
        "name": "RunBeat Sport",
        "category": "headphones",
        "brand": "RunBeat",
        "price": 3499,
        "rating": 4.2,
        "features": [
            "Wireless",
            "Microphone",
            "Water resistance",
            "Fast charge",
            "USB-C",
        ],
        "specs": {
            "Type": "In-ear neckband / sport earbuds",
            "Battery Life": "22 hours total",
            "Drivers": "11 mm dynamic",
            "Protection": "IPX5 sweat resistant",
            "Weight": "32 g",
        },
        "pros": [
            "IPX5 sweatproof for workouts",
            "Budget friendly with fast charge",
        ],
        "cons": [
            "No active noise cancellation",
            "Average microphone in windy areas",
        ],
        "is_sample": 1,
    },
    {
        "name": "ClearSound Studio",
        "category": "headphones",
        "brand": "ClearSound",
        "price": 12999,
        "rating": 4.8,
        "features": [
            "Noise cancellation",
            "Wireless",
            "Microphone",
            "Long battery",
            "Water resistance",
            "Fast charge",
            "Multipoint",
            "USB-C",
        ],
        "specs": {
            "Type": "Over-ear wireless ANC",
            "Battery Life": "45 hours (ANC off) / 34 hours (ANC on)",
            "Drivers": "42 mm balanced",
            "Protection": "IPX4 splash resistant",
            "Connectivity": "Bluetooth 5.3 multipoint + 3.5 mm",
        },
        "pros": [
            "Matches all 8 headphone features",
            "Highest rating in Headphones (4.8 / 5)",
            "Multipoint switches smoothly between laptop and phone",
        ],
        "cons": [
            "Bulkier travel case",
            "Higher price than mid-range ANC sets",
        ],
        "is_sample": 1,
    },
    {
        "name": "AirBuds Basic",
        "category": "headphones",
        "brand": "AirBuds",
        "price": 1999,
        "rating": 3.9,
        "features": [
            "Wireless",
            "Microphone",
            "USB-C",
        ],
        "specs": {
            "Type": "True wireless earbuds",
            "Battery Life": "14 hours with case",
            "Drivers": "10 mm dynamic",
            "Charging": "USB-C standard",
            "Weight": "38 g with case",
        },
        "pros": [
            "Lowest price in Headphones",
            "Pocket-friendly charging case",
        ],
        "cons": [
            "Short 14-hour total battery",
            "No ANC or water resistance",
        ],
        "is_sample": 1,
    },
    {
        "name": "BassPulse 500",
        "category": "headphones",
        "brand": "BassPulse",
        "price": 4999,
        "rating": 4.3,
        "features": [
            "Wireless",
            "Microphone",
            "Long battery",
            "Fast charge",
            "Multipoint",
            "USB-C",
        ],
        "specs": {
            "Type": "Over-ear wireless",
            "Battery Life": "50 hours total",
            "Drivers": "40 mm bass-tuned",
            "Connectivity": "Bluetooth 5.3 multipoint",
            "Weight": "235 g",
        },
        "pros": [
            "50-hour battery life under ₹5,000",
            "Multipoint connectivity included",
        ],
        "cons": [
            "No active noise cancellation",
            "No water resistance",
        ],
        "is_sample": 1,
    },
    {
        "name": "CommutePro ANC",
        "category": "headphones",
        "brand": "CommutePro",
        "price": 6499,
        "rating": 4.5,
        "features": [
            "Noise cancellation",
            "Wireless",
            "Microphone",
            "Long battery",
            "Water resistance",
            "Fast charge",
            "USB-C",
        ],
        "specs": {
            "Type": "True wireless ANC earbuds",
            "Battery Life": "36 hours with case",
            "Drivers": "11 mm composite",
            "Protection": "IPX4 splash resistant",
            "Charging": "USB-C fast charge",
        },
        "pros": [
            "7 of 8 features at ₹6,499",
            "Effective ANC for daily commutes",
        ],
        "cons": [
            "No multipoint pairing",
        ],
        "is_sample": 1,
    },
    {
        "name": "FeatherPods Lite",
        "category": "headphones",
        "brand": "Feather",
        "price": 2799,
        "rating": 4.1,
        "features": [
            "Wireless",
            "Microphone",
            "Water resistance",
            "USB-C",
        ],
        "specs": {
            "Type": "True wireless earbuds",
            "Battery Life": "20 hours with case",
            "Drivers": "10 mm dynamic",
            "Protection": "IPX4 splash resistant",
            "Weight": "34 g with case",
        },
        "pros": [
            "Light comfortable fit with IPX4 protection",
            "Affordable everyday price",
        ],
        "cons": [
            "No fast charge or ANC",
        ],
        "is_sample": 1,
    },
    {
        "name": "StudioMax Wireless",
        "category": "headphones",
        "brand": "Studio",
        "price": 10499,
        "rating": 4.7,
        "features": [
            "Noise cancellation",
            "Wireless",
            "Microphone",
            "Long battery",
            "Fast charge",
            "Multipoint",
            "USB-C",
        ],
        "specs": {
            "Type": "Over-ear wireless ANC",
            "Battery Life": "42 hours (ANC off) / 32 hours (ANC on)",
            "Drivers": "40 mm neodymium",
            "Connectivity": "Bluetooth 5.3 multipoint + wired",
            "Weight": "248 g",
        },
        "pros": [
            "7 of 8 features with clear call quality",
            "Saves ₹2,500 compared with ClearSound Studio",
        ],
        "cons": [
            "Not rated for water resistance",
        ],
        "is_sample": 1,
    },
    # ---------- ELECTRONICS (5) ----------
    {
        "name": "VisionMax 43\" 4K Smart TV",
        "category": "electronics",
        "brand": "VisionMax",
        "price": 26990,
        "rating": 4.4,
        "features": [
            "4K / High-res display",
            "Wi-Fi & Bluetooth",
            "Voice control",
            "Stereo audio",
        ],
        "specs": {
            "Screen": "43\" 4K UHD LED, HDR10",
            "Audio": "24 W Dolby-ready speakers",
            "Ports": "3x HDMI, 2x USB, Optical",
            "Connectivity": "Dual-band Wi-Fi, Bluetooth 5.1",
            "Smart OS": "Voice remote with streaming apps",
        },
        "pros": [
            "Crisp 4K panel under ₹27,000",
            "Built-in voice remote and dual-band Wi-Fi",
        ],
        "cons": [
            "No battery (wall-powered only)",
            "Standard 60 Hz refresh rate",
        ],
        "is_sample": 1,
    },
    {
        "name": "SlateTab Pro 11",
        "category": "electronics",
        "brand": "SlateWorks",
        "price": 21999,
        "rating": 4.5,
        "features": [
            "4K / High-res display",
            "Wi-Fi & Bluetooth",
            "Long battery",
            "Fast charging",
            "Stereo audio",
            "USB-C",
        ],
        "specs": {
            "Display": "11\" 2.5K IPS, 90 Hz",
            "Memory / Storage": "8 GB / 128 GB",
            "Battery": "8000 mAh, 33W USB-C",
            "Speakers": "Quad stereo speakers",
            "Weight": "495 g",
        },
        "pros": [
            "Sharp 2.5K display with quad speakers",
            "All-day battery with USB-C fast charging",
        ],
        "cons": [
            "Stylus sold separately",
            "Not water resistant",
        ],
        "is_sample": 1,
    },
    {
        "name": "ChronoFit Active Watch",
        "category": "electronics",
        "brand": "ChronoFit",
        "price": 5499,
        "rating": 4.3,
        "features": [
            "Wi-Fi & Bluetooth",
            "Long battery",
            "Water resistance",
            "Fast charging",
            "Voice control",
        ],
        "specs": {
            "Display": "1.78\" AMOLED Always-On",
            "Battery Life": "Up to 10 days",
            "Sensors": "Heart rate, SpO2, GPS",
            "Water Rating": "5 ATM swim resistant",
            "Compatibility": "Android & iOS",
        },
        "pros": [
            "5 ATM water resistance and built-in GPS",
            "10-day typical battery life",
        ],
        "cons": [
            "Small screen for long messages",
            "Proprietary magnetic charger",
        ],
        "is_sample": 1,
    },
    {
        "name": "BoomBox Mini BT Speaker",
        "category": "electronics",
        "brand": "SoundPeak",
        "price": 3299,
        "rating": 4.6,
        "features": [
            "Wi-Fi & Bluetooth",
            "Long battery",
            "Water resistance",
            "Stereo audio",
            "USB-C",
        ],
        "specs": {
            "Output": "20 W dual passive radiators",
            "Battery Life": "16 hours playback",
            "Protection": "IP67 dust and waterproof",
            "Connectivity": "Bluetooth 5.3, AUX-in",
            "Charging": "USB-C (3 hrs full charge)",
        },
        "pros": [
            "Punchy stereo output for compact size",
            "IP67 waterproof for outdoor use",
        ],
        "cons": [
            "No voice assistant microphone",
            "No fast-charge mode",
        ],
        "is_sample": 1,
    },
    {
        "name": "TrailCam 4K Action",
        "category": "electronics",
        "brand": "TrailGear",
        "price": 14999,
        "rating": 4.4,
        "features": [
            "4K / High-res display",
            "Wi-Fi & Bluetooth",
            "Water resistance",
            "Fast charging",
            "Voice control",
            "USB-C",
        ],
        "specs": {
            "Video": "4K 60 fps, electronic stabilisation",
            "Waterproof": "Up to 10 m without case",
            "Storage": "microSD up to 512 GB",
            "Battery": "1720 mAh removable",
            "Ports": "USB-C",
        },
        "pros": [
            "True 4K 60 fps with built-in waterproofing",
            "Removable battery swaps easily",
        ],
        "cons": [
            "Low-light noise above ISO 1600",
            "No built-in stereo speaker",
        ],
        "is_sample": 1,
    },
    # ---------- HOME APPLIANCES (5) ----------
    {
        "name": "PureAir H13 Purifier",
        "category": "home_appliances",
        "brand": "BreezeHome",
        "price": 11999,
        "rating": 4.6,
        "features": [
            "Energy efficient",
            "Digital display",
            "Auto shut-off",
            "Low noise",
            "Smart app control",
            "HEPA / Multi-stage filter",
            "Timer mode",
        ],
        "specs": {
            "Room Coverage": "Up to 450 sq ft",
            "CADR": "380 m³/h",
            "Filter": "True H13 HEPA + Activated Carbon",
            "Noise Level": "24 dB sleep mode",
            "Power": "38 W brushless motor",
        },
        "pros": [
            "Whisper-quiet 24 dB sleep mode",
            "Real-time PM2.5 readout and app scheduling",
        ],
        "cons": [
            "Replacement filters needed every 6–8 months",
        ],
        "is_sample": 1,
    },
    {
        "name": "SweepBot R2 Vacuum",
        "category": "home_appliances",
        "brand": "CleanMate",
        "price": 19999,
        "rating": 4.4,
        "features": [
            "Energy efficient",
            "Auto shut-off",
            "Low noise",
            "Smart app control",
            "HEPA / Multi-stage filter",
            "Timer mode",
            "Compact design",
        ],
        "specs": {
            "Suction": "3000 Pa LiDAR navigation",
            "Runtime": "120 min (auto-dock recharge)",
            "Dustbin": "450 ml washable + HEPA filter",
            "Mop Tank": "250 ml electronic control",
            "Height": "8.2 cm slim profile",
        },
        "pros": [
            "Accurate multi-room mapping via app",
            "Auto-docks and shuts off when finished",
        ],
        "cons": [
            "Struggles with high-pile thick rugs",
            "No self-emptying dock included",
        ],
        "is_sample": 1,
    },
    {
        "name": "CrispAir 5.5L Air Fryer",
        "category": "home_appliances",
        "brand": "KitchenPro",
        "price": 6499,
        "rating": 4.5,
        "features": [
            "Energy efficient",
            "Digital display",
            "Auto shut-off",
            "Timer mode",
            "Compact design",
        ],
        "specs": {
            "Capacity": "5.5 litres non-stick basket",
            "Power": "1500 W rapid air circulation",
            "Presets": "8 one-touch cooking modes",
            "Temperature": "80°C – 200°C",
            "Cleaning": "Dishwasher-safe basket",
        },
        "pros": [
            "Even browning with up to 85% less oil",
            "Clear digital timer and auto shut-off",
        ],
        "cons": [
            "Fan noise noticeable at max heat",
            "No smart app integration",
        ],
        "is_sample": 1,
    },
    {
        "name": "HeatWave 28L Microwave",
        "category": "home_appliances",
        "brand": "HomeChef",
        "price": 13490,
        "rating": 4.3,
        "features": [
            "Digital display",
            "Auto shut-off",
            "Timer mode",
            "Compact design",
        ],
        "specs": {
            "Type": "28L Convection + Grill",
            "Power": "900 W microwave / 1400 W grill",
            "Cavity": "Stainless steel easy-clean",
            "Auto Menus": "101 regional recipes",
            "Safety": "Child lock + auto shut-off",
        },
        "pros": [
            "Spacious cavity handles family baking",
            "Durable stainless-steel interior",
        ],
        "cons": [
            "Higher electricity draw in convection mode",
            "No Wi-Fi or app control",
        ],
        "is_sample": 1,
    },
    {
        "name": "GrindEase 750W Mixer",
        "category": "home_appliances",
        "brand": "SpiceCraft",
        "price": 3899,
        "rating": 4.2,
        "features": [
            "Energy efficient",
            "Auto shut-off",
            "Compact design",
        ],
        "specs": {
            "Motor": "750 W copper-wound",
            "Jars": "3 stainless jars (1.5L, 1.0L, 0.4L)",
            "Safety": "Overload auto shut-off breaker",
            "Speeds": "3 speeds + pulse mode",
            "Warranty": "2 years motor warranty",
        },
        "pros": [
            "Budget-friendly copper motor handles dry spices",
            "Overload protection prevents burnout",
        ],
        "cons": [
            "Loud during wet grinding",
            "Basic rotary dial (no digital timer)",
        ],
        "is_sample": 1,
    },
    # ---------- FASHION (5) ----------
    {
        "name": "StrideAir Running Shoes",
        "category": "fashion",
        "brand": "Stride",
        "price": 3999,
        "rating": 4.5,
        "features": [
            "Breathable fabric",
            "Lightweight",
            "Ergonomic fit",
            "Durable stitching",
            "Machine washable",
        ],
        "specs": {
            "Upper": "Engineered knit mesh",
            "Sole": "Dual-density EVA foam + rubber grip",
            "Weight": "245 g (per shoe, UK 8)",
            "Sizes": "UK 6 – UK 11",
            "Care": "Cold gentle machine wash",
        },
        "pros": [
            "Very breathable mesh keeps feet cool",
            "Lightweight cushioning for daily 5K runs",
        ],
        "cons": [
            "Not waterproof in heavy rain",
        ],
        "is_sample": 1,
    },
    {
        "name": "UrbanHide Leather Backpack",
        "category": "fashion",
        "brand": "UrbanHide",
        "price": 4799,
        "rating": 4.6,
        "features": [
            "Water resistant",
            "Ergonomic fit",
            "Durable stitching",
            "Padded compartment",
        ],
        "specs": {
            "Capacity": "22 litres",
            "Laptop Fit": "Up to 15.6\" padded sleeve",
            "Material": "Full-grain treated vegan leather",
            "Straps": "Breathable contoured shoulder straps",
            "Pockets": "6 organizer compartments + bottle slot",
        },
        "pros": [
            "Structured office-ready silhouette",
            "Rain-resistant exterior with thick laptop padding",
        ],
        "cons": [
            "Heavier than nylon backpacks (1.05 kg)",
            "Spot clean only",
        ],
        "is_sample": 1,
    },
    {
        "name": "BreezeLoom Linen Blazer",
        "category": "fashion",
        "brand": "BreezeLoom",
        "price": 5499,
        "rating": 4.3,
        "features": [
            "Breathable fabric",
            "Lightweight",
            "Ergonomic fit",
            "Durable stitching",
        ],
        "specs": {
            "Fabric": "60% European Linen, 40% Cotton",
            "Fit": "Tailored slim fit",
            "Lining": "Half-lined for summer comfort",
            "Closure": "Two-button single breasted",
            "Care": "Dry clean recommended",
        },
        "pros": [
            "Cool and airy for humid climates",
            "Sharp tailored shoulders for smart-casual wear",
        ],
        "cons": [
            "Wrinkles more easily than polyester",
            "Not machine washable",
        ],
        "is_sample": 1,
    },
    {
        "name": "SunShield Polarized Shades",
        "category": "fashion",
        "brand": "OptiView",
        "price": 2299,
        "rating": 4.4,
        "features": [
            "Water resistant",
            "Lightweight",
            "UV protection",
            "Ergonomic fit",
        ],
        "specs": {
            "Lens": "UV400 Polarized TAC lenses",
            "Frame": "TR90 flexible matte frame",
            "Weight": "22 g",
            "Includes": "Hard zip case + microfiber cloth",
            "Style": "Classic Wayfarer unisex",
        },
        "pros": [
            "Cuts road glare with UV400 protection",
            "Featherlight frame comfortable for long drives",
        ],
        "cons": [
            "No anti-scratch glass upgrade",
        ],
        "is_sample": 1,
    },
    {
        "name": "AllWeather Utility Jacket",
        "category": "fashion",
        "brand": "NorthTrail",
        "price": 3299,
        "rating": 4.2,
        "features": [
            "Breathable fabric",
            "Water resistant",
            "Lightweight",
            "UV protection",
            "Durable stitching",
            "Machine washable",
        ],
        "specs": {
            "Shell": "Ripstop polyester with DWR coating",
            "Sun Rating": "UPF 40+ fabric",
            "Pockets": "2 zip hand pockets + 1 chest zip",
            "Packability": "Folds into internal zip pouch",
            "Care": "Machine washable cold",
        },
        "pros": [
            "Blocks wind and light rain effortlessly",
            "Packs down small for travel bags",
        ],
        "cons": [
            "Not insulated for sub-10°C winters",
        ],
        "is_sample": 1,
    },
    # ---------- ACCESSORIES (5) ----------
    {
        "name": "VoltCore 100W GaN Charger",
        "category": "accessories",
        "brand": "VoltCore",
        "price": 3499,
        "rating": 4.7,
        "features": [
            "Fast charging",
            "Compact design",
            "USB-C",
            "Durable build",
            "Multi-device support",
            "Travel ready",
        ],
        "specs": {
            "Output": "100 W total (PD 3.0 & PPS)",
            "Ports": "2x USB-C, 1x USB-A",
            "Technology": "Gallium Nitride (GaN III)",
            "Plug": "Foldable India/US compatible pins",
            "Weight": "205 g",
        },
        "pros": [
            "Charges a laptop and phone simultaneously",
            "Compact pocket size replaces bulky bricks",
        ],
        "cons": [
            "USB-C cable not included in box",
        ],
        "is_sample": 1,
    },
    {
        "name": "KeyCraft TKL Mech Keyboard",
        "category": "accessories",
        "brand": "KeyCraft",
        "price": 4999,
        "rating": 4.6,
        "features": [
            "Compact design",
            "USB-C",
            "Durable build",
            "Multi-device support",
            "Wireless",
            "Backlit",
        ],
        "specs": {
            "Layout": "84-key Tenkeyless (75%)",
            "Switches": "Hot-swappable tactile brown",
            "Connectivity": "Bluetooth 5.1 (3 devices) + USB-C",
            "Backlight": "White LED, 12 lighting modes",
            "Battery": "3000 mAh rechargeable",
        },
        "pros": [
            "Hot-swappable switches and solid aluminum frame",
            "Pairs with laptop, tablet, and phone",
        ],
        "cons": [
            "No dedicated numpad",
            "Slightly taller typing angle",
        ],
        "is_sample": 1,
    },
    {
        "name": "ChargeMax 20K Power Bank",
        "category": "accessories",
        "brand": "VoltCore",
        "price": 2499,
        "rating": 4.5,
        "features": [
            "Fast charging",
            "USB-C",
            "Durable build",
            "Multi-device support",
            "Travel ready",
        ],
        "specs": {
            "Capacity": "20,000 mAh Li-Polymer",
            "Output": "45 W USB-C PD + 22.5 W USB-A",
            "Ports": "2x USB-C (in/out), 1x USB-A",
            "Display": "LED battery percentage indicator",
            "Safety": "Airline-safe cabin compliant",
        },
        "pros": [
            "Enough power for 3–4 full phone charges",
            "45 W output tops up ultrabooks in a pinch",
        ],
        "cons": [
            "Weighs 390 g in a jacket pocket",
        ],
        "is_sample": 1,
    },
    {
        "name": "FlexGuard 15\" Laptop Sleeve",
        "category": "accessories",
        "brand": "FlexGuard",
        "price": 1299,
        "rating": 4.4,
        "features": [
            "Compact design",
            "Durable build",
            "Travel ready",
        ],
        "specs": {
            "Fit": "14\" to 15.6\" laptops",
            "Protection": "360° corner foam + water-repellent outer",
            "Lining": "Soft anti-scratch fleece interior",
            "Storage": "Front zip pocket for charger & mouse",
            "Weight": "280 g",
        },
        "pros": [
            "Great corner impact padding at a low price",
            "Front pocket keeps cables tidy",
        ],
        "cons": [
            "No shoulder strap",
        ],
        "is_sample": 1,
    },
    {
        "name": "LinkHub 7-in-1 USB-C Dock",
        "category": "accessories",
        "brand": "LinkTech",
        "price": 2899,
        "rating": 4.3,
        "features": [
            "Fast charging",
            "Compact design",
            "USB-C",
            "Durable build",
            "Multi-device support",
            "Travel ready",
        ],
        "specs": {
            "Video": "4K @ 60 Hz HDMI output",
            "Power Delivery": "100 W pass-through charging",
            "Data Ports": "2x USB 3.2 (5 Gbps), SD & microSD",
            "Body": "Brushed anodized aluminum",
            "Cable": "Braided 18 cm USB-C tether",
        },
        "pros": [
            "Adds HDMI, SD slots, and USB-A to slim laptops",
            "100 W pass-through keeps laptop charging",
        ],
        "cons": [
            "Gets warm under sustained 4K video + charging",
            "No Ethernet port",
        ],
        "is_sample": 1,
    },
]


def validate_seed_data(products: list[dict[str, Any]]) -> None:
    """Sanity-check seed records so scores remain fair and consistent."""
    seen_names: set[str] = set()
    counts: dict[str, int] = {c: 0 for c in CATEGORY_FEATURES}
    for prod in products:
        name = prod["name"]
        if name in seen_names:
            raise ValueError(f"Duplicate product name in seed data: {name}")
        seen_names.add(name)

        cat = prod["category"]
        if cat not in CATEGORY_FEATURES:
            raise ValueError(f"Invalid category '{cat}' for {name}")
        counts[cat] += 1

        allowed = set(CATEGORY_FEATURES[cat])
        unknown = [f for f in prod["features"] if f not in allowed]
        if unknown:
            raise ValueError(f"Unknown feature(s) {unknown} for {name} ({cat})")

        if prod["price"] <= 0:
            raise ValueError(f"Price must be > 0 for {name}")
        if not (0 <= prod["rating"] <= 5):
            raise ValueError(f"Rating out of range for {name}")
        if prod.get("is_sample") != 1:
            raise ValueError(f"Seed product {name} must be marked is_sample=1")

    for cat, count in counts.items():
        min_required = 8 if cat in CORE_CATEGORIES else 5
        if count < min_required:
            raise ValueError(f"Category '{cat}' needs at least {min_required} products, found {count}")
    if len(products) < 25:
        raise ValueError(f"Catalogue needs at least 25 products, found {len(products)}")


def seed_database(db_path: str | Path = DEFAULT_DB_PATH) -> int:
    """Initialize schema and insert sample products idempotently. Returns newly inserted count."""
    validate_seed_data(SAMPLE_PRODUCTS)

    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    inserted = 0
    conn = sqlite3.connect(str(target))
    try:
        migrate_db(conn)
        for prod in SAMPLE_PRODUCTS:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO products
                    (name, category, brand, price, rating, features, specs, pros, cons, is_sample)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prod["name"],
                    prod["category"],
                    prod["brand"],
                    int(prod["price"]),
                    float(prod["rating"]),
                    json.dumps(prod["features"], ensure_ascii=False),
                    json.dumps(prod["specs"], ensure_ascii=False),
                    json.dumps(prod["pros"], ensure_ascii=False),
                    json.dumps(prod["cons"], ensure_ascii=False),
                    int(prod["is_sample"]),
                ),
            )
            inserted += cursor.rowcount
        conn.commit()
    finally:
        conn.close()
    return inserted


if __name__ == "__main__":
    added = seed_database()
    print(f"Seed complete. Database: {DEFAULT_DB_PATH} (inserted {added} new products).")
