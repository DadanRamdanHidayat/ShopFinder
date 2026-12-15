-- =====================================================================
-- ShopFinder - Index PostgreSQL (Neon)
-- Jalankan SETELAH schema.sql. Aman dijalankan berulang.
-- =====================================================================

-- pg_trgm membuat pencarian ILIKE '%kata%' pada judul produk bisa memakai index.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX IF NOT EXISTS idx_offers_product   ON gold_offers (product_id);
CREATE INDEX IF NOT EXISTS idx_offers_store     ON gold_offers (store);
CREATE INDEX IF NOT EXISTS idx_products_category ON gold_products (category);
CREATE INDEX IF NOT EXISTS idx_products_title_trgm
    ON gold_products USING gin (lower(title) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_wishlist_user    ON wishlist (user_id);
