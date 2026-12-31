"""SQLite data access layer using strictly parameterized queries and safe migrations."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Flask, current_app, g

from app.config import CATEGORIES, CATEGORY_FEATURES, CATEGORY_LABELS, SCHEMA_PATH

_SORT_SQL: dict[str, str] = {
    "default": "id ASC",
    "price_asc": "price ASC, id ASC",
    "price_desc": "price DESC, id ASC",
    "name_asc": "LOWER(name) ASC, id ASC",
    "rating_desc": "rating DESC, price ASC, id ASC",
}

_PRODUCT_EXTRA_COLUMNS: tuple[tuple[str, str], ...] = (
    ("description", "TEXT NOT NULL DEFAULT ''"),
    ("image_url", "TEXT NOT NULL DEFAULT ''"),
    ("product_link", "TEXT NOT NULL DEFAULT ''"),
    ("created_at", "TEXT"),
)


def _row_to_product(row: sqlite3.Row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "brand": row["brand"],
        "price": row["price"],
        "rating": row["rating"],
        "features": json.loads(row["features"]),
        "specs": json.loads(row["specs"]),
        "pros": json.loads(row["pros"]),
        "cons": json.loads(row["cons"]),
        "is_sample": bool(row["is_sample"]),
        "description": row["description"] if "description" in keys and row["description"] else "",
        "image_url": row["image_url"] if "image_url" in keys and row["image_url"] else "",
        "product_link": row["product_link"] if "product_link" in keys and row["product_link"] else "",
        "created_at": row["created_at"] if "created_at" in keys else None,
    }


def _row_to_history(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "type": row["type"],
        "summary": row["summary"],
        "product_ids": json.loads(row["product_ids"]),
        "request": json.loads(row["request"]),
        "created_at": row["created_at"],
    }


def migrate_db(conn: sqlite3.Connection) -> None:
    """Safely upgrade existing Part 2 databases without losing any records."""
    conn.execute("PRAGMA foreign_keys = ON")

    # Apply base tables if missing (CREATE TABLE IF NOT EXISTS).
    # Create products table first before indexes referencing new columns.
    existing_tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if "products" not in existing_tables:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(schema_sql)
        conn.commit()
        return

    # Add Part 3 columns to existing products table if missing.
    existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(products)").fetchall()}
    for col_name, col_def in _PRODUCT_EXTRA_COLUMNS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE products ADD COLUMN {col_name} {col_def}")

    # Create wishlist table & Part 3 indexes if missing.
    conn.execute("CREATE INDEX IF NOT EXISTS idx_products_brand ON products (brand)")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS wishlist (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL UNIQUE,
            created_at TEXT    NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_wishlist_created_at ON wishlist (created_at DESC, id DESC)"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS history (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            type        TEXT    NOT NULL CHECK (type IN ('comparison', 'recommendation')),
            summary     TEXT    NOT NULL,
            product_ids TEXT    NOT NULL CHECK (json_valid(product_ids)),
            request     TEXT    NOT NULL CHECK (json_valid(request)),
            created_at  TEXT    NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_history_created_at ON history (created_at DESC, id DESC)"
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_history_type ON history (type)")
    conn.commit()


def get_db() -> sqlite3.Connection:
    """Return a request-scoped SQLite connection."""
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE_PATH"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc: BaseException | None = None) -> None:
    """Close the request-scoped SQLite connection if open."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app: Flask) -> None:
    """Ensure the database schema exists and apply non-destructive migrations."""
    db_path = Path(app.config["DATABASE_PATH"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        migrate_db(conn)
    finally:
        conn.close()


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcard characters so user input is matched literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_products(
    *,
    q: str = "",
    category: str | None = None,
    brand: str = "",
    min_price: float | None = None,
    max_price: float | None = None,
    sort: str = "default",
) -> list[dict[str, Any]]:
    """Query products with parameterized filters and allowlisted sorting."""
    clauses: list[str] = []
    params: list[Any] = []

    if q:
        pattern = f"%{_escape_like(q.lower())}%"
        clauses.append(
            "(LOWER(name) LIKE ? ESCAPE '\\' OR LOWER(brand) LIKE ? ESCAPE '\\' "
            "OR LOWER(description) LIKE ? ESCAPE '\\')"
        )
        params.extend([pattern, pattern, pattern])

    if category:
        clauses.append("category = ?")
        params.append(category)

    if brand:
        clauses.append("LOWER(brand) = ?")
        params.append(brand.strip().lower())

    if min_price is not None:
        clauses.append("price >= ?")
        params.append(min_price)

    if max_price is not None:
        clauses.append("price <= ?")
        params.append(max_price)

    order_clause = _SORT_SQL.get(sort, _SORT_SQL["default"])
    sql = "SELECT * FROM products"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += f" ORDER BY {order_clause}"

    rows = get_db().execute(sql, params).fetchall()
    return [_row_to_product(row) for row in rows]


def list_brands(category: str | None = None) -> list[str]:
    if category:
        rows = (
            get_db()
            .execute(
                "SELECT DISTINCT brand FROM products WHERE category = ? ORDER BY LOWER(brand) ASC",
                (category,),
            )
            .fetchall()
        )
    else:
        rows = (
            get_db()
            .execute("SELECT DISTINCT brand FROM products ORDER BY LOWER(brand) ASC")
            .fetchall()
        )
    return [row["brand"] for row in rows]


def suggest_products(q: str, limit: int = 8) -> list[dict[str, Any]]:
    cleaned = q.strip().lower()
    if not cleaned:
        return []
    escaped = _escape_like(cleaned)
    pattern = f"%{escaped}%"
    prefix = f"{escaped}%"
    rows = (
        get_db()
        .execute(
            """
            SELECT id, name, brand, category, price, is_sample
            FROM products
            WHERE LOWER(name) LIKE ? ESCAPE '\\' OR LOWER(brand) LIKE ? ESCAPE '\\'
            ORDER BY
                CASE WHEN LOWER(name) LIKE ? ESCAPE '\\' THEN 0 ELSE 1 END,
                LOWER(name) ASC
            LIMIT ?
            """,
            (pattern, pattern, prefix, int(limit)),
        )
        .fetchall()
    )
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "brand": r["brand"],
            "category": r["category"],
            "price": r["price"],
            "is_sample": bool(r["is_sample"]),
        }
        for r in rows
    ]


def get_product_by_id(product_id: int) -> dict[str, Any] | None:
    row = get_db().execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    return _row_to_product(row) if row is not None else None


def get_product_by_name_ci(name: str, *, exclude_id: int | None = None) -> dict[str, Any] | None:
    if exclude_id is not None:
        row = (
            get_db()
            .execute(
                "SELECT * FROM products WHERE LOWER(name) = ? AND id != ?",
                (name.strip().lower(), exclude_id),
            )
            .fetchone()
        )
    else:
        row = (
            get_db()
            .execute(
                "SELECT * FROM products WHERE LOWER(name) = ?",
                (name.strip().lower(),),
            )
            .fetchone()
        )
    return _row_to_product(row) if row is not None else None


def get_products_by_ids(product_ids: list[int]) -> list[dict[str, Any]]:
    if not product_ids:
        return []
    placeholders = ", ".join("?" for _ in product_ids)
    sql = f"SELECT * FROM products WHERE id IN ({placeholders})"
    rows = get_db().execute(sql, product_ids).fetchall()
    return [_row_to_product(row) for row in rows]


def create_custom_product(data: dict[str, Any]) -> dict[str, Any]:
    """Insert a user-added product with is_sample strictly set to 0."""
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    db = get_db()
    with db:
        cursor = db.execute(
            """
            INSERT INTO products
                (name, category, brand, price, rating, features, specs, pros, cons,
                 is_sample, description, image_url, product_link, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)
            """,
            (
                data["name"],
                data["category"],
                data["brand"],
                int(data["price"]),
                float(data.get("rating", 4.0)),
                json.dumps(data.get("features", []), ensure_ascii=False),
                json.dumps(data.get("specs", {}), ensure_ascii=False),
                json.dumps(data.get("pros", []), ensure_ascii=False),
                json.dumps(data.get("cons", []), ensure_ascii=False),
                data.get("description", ""),
                data.get("image_url", ""),
                data.get("product_link", ""),
                created_at,
            ),
        )
        new_id = cursor.lastrowid
    created = get_product_by_id(int(new_id))
    assert created is not None
    return created


def update_custom_product(product_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
    """Update fields on a user-added product (caller must enforce is_sample == False)."""
    existing = get_product_by_id(product_id)
    if existing is None or existing["is_sample"]:
        return None

    new_category = data.get("category", existing["category"])
    if "features" in data:
        new_features = data["features"]
    elif new_category != existing["category"]:
        allowed_lower = {f.lower() for f in CATEGORY_FEATURES.get(new_category, [])}
        new_features = [f for f in existing["features"] if f.lower() in allowed_lower]
    else:
        new_features = existing["features"]

    merged = {
        "name": data.get("name", existing["name"]),
        "category": new_category,
        "brand": data.get("brand", existing["brand"]),
        "price": int(data.get("price", existing["price"])),
        "rating": float(data.get("rating", existing["rating"])),
        "features": new_features,
        "specs": data.get("specs", existing["specs"]),
        "pros": data.get("pros", existing["pros"]),
        "cons": data.get("cons", existing["cons"]),
        "description": data.get("description", existing["description"]),
        "image_url": data.get("image_url", existing["image_url"]),
        "product_link": data.get("product_link", existing["product_link"]),
    }

    db = get_db()
    with db:
        db.execute(
            """
            UPDATE products
            SET name = ?, category = ?, brand = ?, price = ?, rating = ?,
                features = ?, specs = ?, pros = ?, cons = ?,
                description = ?, image_url = ?, product_link = ?
            WHERE id = ? AND is_sample = 0
            """,
            (
                merged["name"],
                merged["category"],
                merged["brand"],
                merged["price"],
                merged["rating"],
                json.dumps(merged["features"], ensure_ascii=False),
                json.dumps(merged["specs"], ensure_ascii=False),
                json.dumps(merged["pros"], ensure_ascii=False),
                json.dumps(merged["cons"], ensure_ascii=False),
                merged["description"],
                merged["image_url"],
                merged["product_link"],
                product_id,
            ),
        )
    return get_product_by_id(product_id)


def delete_custom_product(product_id: int) -> bool:
    """Delete a user-added product ONLY (never sample products)."""
    db = get_db()
    with db:
        cursor = db.execute("DELETE FROM products WHERE id = ? AND is_sample = 0", (product_id,))
        return cursor.rowcount > 0


# ---------- Wishlist ----------


def list_wishlist() -> list[dict[str, Any]]:
    rows = (
        get_db()
        .execute(
            """
            SELECT p.*, w.created_at AS added_at
            FROM wishlist w
            JOIN products p ON p.id = w.product_id
            ORDER BY w.created_at DESC, w.id DESC
            """
        )
        .fetchall()
    )
    items: list[dict[str, Any]] = []
    for row in rows:
        item = _row_to_product(row)
        item["added_at"] = row["added_at"]
        items.append(item)
    return items


def get_wishlist_ids() -> list[int]:
    rows = get_db().execute("SELECT product_id FROM wishlist ORDER BY id ASC").fetchall()
    return [int(r["product_id"]) for r in rows]


def get_wishlist_count() -> int:
    row = get_db().execute("SELECT COUNT(*) AS cnt FROM wishlist").fetchone()
    return int(row["cnt"]) if row else 0


def add_to_wishlist(product_id: int) -> dict[str, Any] | None:
    product = get_product_by_id(product_id)
    if product is None:
        return None
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    db = get_db()
    with db:
        db.execute(
            "INSERT OR IGNORE INTO wishlist (product_id, created_at) VALUES (?, ?)",
            (product_id, created_at),
        )
    row = (
        db.execute(
            """
            SELECT p.*, w.created_at AS added_at
            FROM wishlist w
            JOIN products p ON p.id = w.product_id
            WHERE w.product_id = ?
            """,
            (product_id,),
        )
        .fetchone()
    )
    if row is None:
        return None
    item = _row_to_product(row)
    item["added_at"] = row["added_at"]
    return item


def remove_from_wishlist(product_id: int) -> bool:
    db = get_db()
    with db:
        cursor = db.execute("DELETE FROM wishlist WHERE product_id = ?", (product_id,))
        return cursor.rowcount > 0


# ---------- History ----------


def add_history_entry(
    *,
    entry_type: str,
    summary: str,
    product_ids: list[int],
    request_data: dict[str, Any],
) -> dict[str, Any]:
    """Persist a comparison or recommendation event atomically."""
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    db = get_db()
    with db:
        cursor = db.execute(
            """
            INSERT INTO history (type, summary, product_ids, request, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                entry_type,
                summary,
                json.dumps(product_ids, ensure_ascii=False),
                json.dumps(request_data, ensure_ascii=False),
                created_at,
            ),
        )
        new_id = cursor.lastrowid
    return {
        "id": new_id,
        "type": entry_type,
        "summary": summary,
        "product_ids": product_ids,
        "request": request_data,
        "created_at": created_at,
    }


def list_history() -> list[dict[str, Any]]:
    """Return history items newest first (FR-39)."""
    rows = (
        get_db()
        .execute("SELECT * FROM history ORDER BY created_at DESC, id DESC")
        .fetchall()
    )
    return [_row_to_history(row) for row in rows]


def clear_history() -> int:
    """Delete all history items and return the number deleted."""
    db = get_db()
    with db:
        cursor = db.execute("DELETE FROM history")
        return cursor.rowcount


# ---------- Dashboard Stats ----------


def get_dashboard_stats() -> dict[str, Any]:
    db = get_db()
    totals = db.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN is_sample = 1 THEN 1 ELSE 0 END), 0) AS sample_count,
            COALESCE(SUM(CASE WHEN is_sample = 0 THEN 1 ELSE 0 END), 0) AS custom_count,
            COALESCE(ROUND(AVG(price)), 0) AS avg_price,
            COALESCE(ROUND(AVG(rating), 2), 0) AS avg_rating
        FROM products
        """
    ).fetchone()

    cat_rows = db.execute(
        """
        SELECT
            category,
            COUNT(*) AS count,
            ROUND(AVG(price)) AS avg_price,
            MIN(price) AS min_price,
            MAX(price) AS max_price
        FROM products
        GROUP BY category
        """
    ).fetchall()
    cat_map = {row["category"]: row for row in cat_rows}
    categories_summary = []
    for key in CATEGORIES:
        r = cat_map.get(key)
        categories_summary.append(
            {
                "key": key,
                "label": CATEGORY_LABELS.get(key, key),
                "count": int(r["count"]) if r else 0,
                "avg_price": int(r["avg_price"]) if r and r["avg_price"] is not None else 0,
                "min_price": int(r["min_price"]) if r and r["min_price"] is not None else 0,
                "max_price": int(r["max_price"]) if r and r["max_price"] is not None else 0,
            }
        )

    history_count_row = db.execute("SELECT COUNT(*) AS cnt FROM history").fetchone()
    wishlist_count = get_wishlist_count()
    recent_history = list_history()[:5]

    return {
        "total_products": int(totals["total"]),
        "sample_products": int(totals["sample_count"]),
        "custom_products": int(totals["custom_count"]),
        "avg_price": int(totals["avg_price"]),
        "avg_rating": float(totals["avg_rating"]),
        "wishlist_count": wishlist_count,
        "history_count": int(history_count_row["cnt"]) if history_count_row else 0,
        "categories": categories_summary,
        "recent_history": recent_history,
    }
