# SmartCart AI — Smart Shopping Decision Assistant

A Flask web app that helps users pick the best products by matching their budget and priority weights against a catalog of 44+ items.

**Live Demo:** https://ai-smart-shopping-decision-assistant.onrender.com

## Features

- Filter products by maximum budget, category, and brand
- Weighted decision scoring with plain-language explanations
- Side-by-side comparison of 2 to 4 products
- Interactive chat assistant and analytics dashboard
- Wishlist tracking and custom product management

## Requirements

- Python 3.10 or newer
- pip

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python data/seed.py
python run.py
```

Open `http://127.0.0.1:5000` in your browser.

## Project Structure

```text
smart-shopping-assistant/
├── app/
├── data/
├── tests/
├── run.py
├── wsgi.py
├── requirements.txt
└── README.md
```

## How It Works

1. The app loads 44 sample items into an SQLite database on startup.
2. Users enter a budget limit and rate priorities like affordability, quality, and features.
3. The scoring engine normalizes product attributes and calculates a weighted score.
4. Top matches are ranked and shown with clear reasons why each fits best.
5.
