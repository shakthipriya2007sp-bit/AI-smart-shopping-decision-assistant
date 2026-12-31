# AI Smart Shopping Decision Assistant (SmartCart AI)

A self-contained local web application built with **Python Flask, Jinja2, SQLite, CSS, and vanilla JavaScript** that helps shoppers compare smartphones (phones), laptops, headphones, electronics, home appliances, fashion, and accessories, stay within budget (₹), understand transparent 0–100 decision scores, and ask questions via a rule-based Python chatbot.

> **Sample data notice:** All 44 products (8 each in the 3 core SRS categories `phones`, `laptops`, `headphones`, plus 5 each in `electronics`, `home_appliances`, `fashion`, and `accessories`) are fictional demonstration records marked with `is_sample = 1`. Prices are not live retailer prices.

## Project Structure

```
smart-shopping-assistant/
  app/
    __init__.py          # Flask application factory, security headers, error handlers
    config.py            # Shared weights, limits, categories, and feature definitions
    database.py          # Parameterized SQLite access layer
    validation.py        # Strict input validation for query strings and JSON bodies
    scoring.py           # SRS §5 scoring engine, value score, badges, BR-01..BR-06 rules
    chatbot.py           # Rule-based intent matcher & INR amount parser (25k / 25,000 / 25000)
    routes.py            # 5 page routes + 7 REST API endpoints
    templates/           # Jinja2 templates converted from Stitch UI
      base.html
      index.html
      compare.html
      recommend.html
      chat.html
      history.html
    static/
      css/style.css      # Design system tokens, accessibility & 360px responsive helpers
      js/api.js          # Fetch wrapper for API-01..API-07
      js/ui.js           # Safe DOM rendering (no innerHTML with untrusted data)
  data/
    schema.sql           # SQLite schema with constraints and indexes
    seed.py              # Idempotent seed script (44 fictional products across 7 categories)
  tests/
    conftest.py          # Isolated temporary DB fixture
    test_scoring.py      # Formulas, worked example (74.1 / 84.5), ties, edge cases
    test_validation.py   # Invalid budgets, IDs, weights, preferences, lengths
    test_chatbot.py      # All 4 intents, INR amount formats, missing info, fallback
    test_api.py          # All 5 pages, all 7 API endpoints, 400/404/413 errors, history
  run.py                 # Entrypoint (debug off by default)
  requirements.txt
  README.md
```

## Requirements

- **Python 3.10+**
- `pip`

## Setup & Run

### Windows (PowerShell)

```powershell
cd smart-shopping-assistant
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python data\seed.py
python run.py
```

### macOS / Linux

```bash
cd smart-shopping-assistant
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python data/seed.py
python run.py
```

Open **http://127.0.0.1:5000** in your browser.

> `run.py` automatically creates and seeds `data/shopping.db` if it does not already exist. Re-running `python data/seed.py` is safe and will not create duplicate rows.

### Optional Environment Variables

- `HOST` (default `127.0.0.1`)
- `PORT` (default `5000`)
- `SMARTCART_DB_PATH` (default `data/shopping.db`)
- `SECRET_KEY` (override for any non-local deployment)
- `FLASK_DEBUG` (default `0` — debug mode is **off** by default)

## Running Tests

```bash
pytest -v
```

## Pages

- `/` — Home catalog (all 44 sample + custom products, search suggestions, smart AI match banner, category/brand/price-range/sort filters, wishlist hearts, compare tray)
- `/dashboard` — KPI overview, best-value & top-rated highlights, category breakdown bars, recent activity
- `/compare` — Side-by-side comparison table (up to 4 items of one category) & price chart
- `/recommendation` — Best choice within budget, 4-factor score breakdown, explanations, alternatives
- `/wishlist` — SQLite-backed saved products wishlist
- `/manage-products` — Add, edit, and delete custom products (`is_sample = 0`; sample products protected)
- `/chat` — Rule-based shopping Q&A
- `/history` — Saved comparisons & recommendations, newest first

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/products?q=&category=&brand=&min_price=&max_price=&sort=` | Search, filter, and sort sample + custom products |
| `GET` | `/api/products/brands?category=` | List distinct brands |
| `GET` | `/api/products/suggest?q=` | Live search suggestions |
| `GET` | `/api/products/recommend-query?q=&category=&budget=` | Smart search-query recommendation |
| `POST` | `/api/products` | Create custom product (`is_sample = 0`) |
| `GET` | `/api/products/<id>` | Full product details, specs, pros, cons |
| `PUT` | `/api/products/<id>` | Update custom product (sample products protected, HTTP 403) |
| `DELETE` | `/api/products/<id>` | Delete custom product (sample products protected, HTTP 403) |
| `GET` | `/api/wishlist` | List wishlist products |
| `POST` | `/api/wishlist` | Add product to wishlist |
| `DELETE` | `/api/wishlist/<product_id>` | Remove product from wishlist |
| `GET` | `/api/dashboard` | Dashboard KPIs, category stats, best-value & top-rated highlights |
| `POST` | `/api/compare` | Compare 2–4 products of one category (saves to history) |
| `POST` | `/api/recommend` | Recommend best within budget + alternatives + reasons (saves to history) |
| `POST` | `/api/chat` | Rule-based shopping Q&A (saves recommendations to history) |
| `GET` | `/api/history` | List saved activity, newest first |
| `DELETE` | `/api/history` | Clear all history |

Errors always return: `{"error": {"code": "...", "message": "...", "field": ...}}`.
