-- AI Smart Shopping Decision Assistant — SQLite Schema
-- Conforms to SRS Section 6.1 & 6.2.

CREATE TABLE IF NOT EXISTS products (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE,
    category     TEXT    NOT NULL CHECK (category IN ('phones', 'laptops', 'headphones', 'electronics', 'home_appliances', 'fashion', 'accessories')),
    brand        TEXT    NOT NULL,
    price        INTEGER NOT NULL CHECK (price > 0),
    rating       REAL    NOT NULL CHECK (rating >= 0 AND rating <= 5),
    features     TEXT    NOT NULL CHECK (json_valid(features)),
    specs        TEXT    NOT NULL CHECK (json_valid(specs)),
    pros         TEXT    NOT NULL CHECK (json_valid(pros)),
    cons         TEXT    NOT NULL CHECK (json_valid(cons)),
    is_sample    INTEGER NOT NULL DEFAULT 1 CHECK (is_sample IN (0, 1)),
    description  TEXT    NOT NULL DEFAULT '',
    image_url    TEXT    NOT NULL DEFAULT '',
    product_link TEXT    NOT NULL DEFAULT '',
    created_at   TEXT
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products (category);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products (brand);
CREATE INDEX IF NOT EXISTS idx_products_price ON products (price);
CREATE INDEX IF NOT EXISTS idx_products_category_price ON products (category, price);

CREATE TABLE IF NOT EXISTS wishlist (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL UNIQUE,
    created_at TEXT    NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_wishlist_created_at ON wishlist (created_at DESC, id DESC);

CREATE TABLE IF NOT EXISTS history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    type        TEXT    NOT NULL CHECK (type IN ('comparison', 'recommendation')),
    summary     TEXT    NOT NULL,
    product_ids TEXT    NOT NULL CHECK (json_valid(product_ids)),
    request     TEXT    NOT NULL CHECK (json_valid(request)),
    created_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_history_created_at ON history (created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_history_type ON history (type);
