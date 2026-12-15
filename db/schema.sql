-- =====================================================================
-- ShopFinder - Skema PostgreSQL (Neon)
-- Semua data produk/harga adalah SIMULASI.
-- Aman dijalankan berulang (IF NOT EXISTS).
-- =====================================================================

-- ---------------------------------------------------------------------
-- LAPISAN GOLD (kolom sama persis dengan data/gold/gold.db)
-- Primary key ditambahkan supaya pipeline bisa UPSERT (ON CONFLICT).
-- ---------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS gold_products (
    product_id   INTEGER PRIMARY KEY,
    title        TEXT,
    brand        TEXT,
    category     TEXT,
    image        TEXT,
    size_label   TEXT,
    n_offers     INTEGER,
    min_total    DOUBLE PRECISION,
    max_total    DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS gold_offers (
    product_id    INTEGER NOT NULL,
    store         TEXT    NOT NULL,
    listing_id    TEXT    PRIMARY KEY,
    raw_title     TEXT,
    price         DOUBLE PRECISION,
    strike        DOUBLE PRECISION,
    claimed_disc  DOUBLE PRECISION,
    strike_share  DOUBLE PRECISION,
    fake          INTEGER,
    true_disc     DOUBLE PRECISION,
    subtotal      DOUBLE PRECISION,
    ship          DOUBLE PRECISION,
    service       DOUBLE PRECISION,
    voucher       DOUBLE PRECISION,
    total         DOUBLE PRECISION,
    ter           DOUBLE PRECISION,
    stock         INTEGER,
    rank_total    INTEGER,
    rank_ter      INTEGER,
    seller        TEXT,
    seller_type   TEXT,
    ship_from     TEXT,
    product_url   TEXT,
    rating        DOUBLE PRECISION,
    reviews       INTEGER,
    sold          INTEGER
);

CREATE TABLE IF NOT EXISTS gold_stores (
    store        TEXT PRIMARY KEY,
    name         TEXT,
    color        TEXT,
    domain       TEXT,
    logo         TEXT,
    icon         TEXT,
    trust        DOUBLE PRECISION,
    fake_rate    DOUBLE PRECISION,
    rating       DOUBLE PRECISION,
    cancel       DOUBLE PRECISION,
    volatility   DOUBLE PRECISION,
    oos_rate     DOUBLE PRECISION,
    ship         DOUBLE PRECISION,
    free_thr     DOUBLE PRECISION,
    service      DOUBLE PRECISION,
    service_pct  DOUBLE PRECISION,
    v_amt        DOUBLE PRECISION,
    v_pct        DOUBLE PRECISION,
    v_cap        DOUBLE PRECISION,
    v_min        DOUBLE PRECISION,
    n            INTEGER,
    n_disc       INTEGER
);

CREATE TABLE IF NOT EXISTS gold_timing (
    product_id     INTEGER NOT NULL,
    store          TEXT    NOT NULL,
    current_price  DOUBLE PRECISION,
    p20            DOUBLE PRECISION,
    median         DOUBLE PRECISION,
    best_hour      INTEGER,
    saving         DOUBLE PRECISION,
    advice         TEXT,
    PRIMARY KEY (product_id, store)
);

CREATE TABLE IF NOT EXISTS gold_history (
    product_id  INTEGER NOT NULL,
    store       TEXT    NOT NULL,
    start_ts    TEXT,          -- format 'YYYY-MM-DD HH:MM'
    step_h      INTEGER,       -- jarak antar titik (jam)
    prices      TEXT,          -- harga dipisah koma
    PRIMARY KEY (product_id, store)
);

CREATE TABLE IF NOT EXISTS gold_meta (
    key    TEXT PRIMARY KEY,
    value  TEXT
);

-- ---------------------------------------------------------------------
-- TABEL APLIKASI (tidak disentuh saat Gold dibangun ulang)
-- ---------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS users (
    user_id        SERIAL PRIMARY KEY,
    username       TEXT        NOT NULL UNIQUE,
    full_name      TEXT        NOT NULL,
    email          TEXT        NOT NULL UNIQUE,
    phone          TEXT,
    password_hash  TEXT        NOT NULL,          -- werkzeug generate_password_hash
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Preferensi belanja + notifikasi (halaman Profil & default form Rekomendasi)
CREATE TABLE IF NOT EXISTS user_prefs (
    user_id            INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    fav_categories     TEXT[]           NOT NULL DEFAULT '{}',   -- kategori UI: Elektronik, Handphone, ...
    fav_marketplaces   TEXT[]           NOT NULL DEFAULT '{}',   -- kode toko: shopee, tokopedia, tiktok, lazada
    default_budget     BIGINT           NOT NULL DEFAULT 5000000,
    min_rating         DOUBLE PRECISION NOT NULL DEFAULT 4.5,
    notif_price_drop   BOOLEAN          NOT NULL DEFAULT TRUE,
    notif_low_stock    BOOLEAN          NOT NULL DEFAULT TRUE,
    notif_recommend    BOOLEAN          NOT NULL DEFAULT TRUE,
    notif_voucher      BOOLEAN          NOT NULL DEFAULT FALSE,
    updated_at         TIMESTAMPTZ      NOT NULL DEFAULT now()
);

-- Sengaja TANPA foreign key ke gold_products: rebuild Gold tidak boleh
-- menghapus/merusak wishlist. Produk yang hilang cukup disaring saat query.
CREATE TABLE IF NOT EXISTS wishlist (
    wishlist_id  SERIAL PRIMARY KEY,
    user_id      INTEGER     NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    product_id   INTEGER     NOT NULL,
    added_price  DOUBLE PRECISION,               -- total termurah saat ditambahkan (untuk info turun harga)
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, product_id)
);

-- ---------------------------------------------------------------------
-- DASHBOARD ADMIN (tabel aplikasi; tidak disentuh saat Gold dibangun ulang)
-- ---------------------------------------------------------------------

-- Peran & status akun. role: 'customer' | 'admin'. Admin dibuat lewat `python -m db.admin_setup`.
ALTER TABLE users ADD COLUMN IF NOT EXISTS role      TEXT    NOT NULL DEFAULT 'customer';
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

-- Penghitung tamu: hanya ID acak dari cookie + waktu pertama datang (tanpa IP / data pribadi).
CREATE TABLE IF NOT EXISTS guest_visitors (
    guest_id    TEXT        PRIMARY KEY,
    first_seen  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Produk yang disembunyikan admin dari pengguna. Tanpa foreign key supaya rebuild Gold aman.
CREATE TABLE IF NOT EXISTS hidden_products (
    product_id  INTEGER     PRIMARY KEY,
    reason      TEXT,
    hidden_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Perubahan admin atas parameter toko. Diterapkan ulang setiap pipeline --to-neon selesai,
-- jadi tidak tertimpa. Kolom NULL = tidak diubah (pakai nilai dari pipeline).
CREATE TABLE IF NOT EXISTS store_overrides (
    store        TEXT PRIMARY KEY,
    trust        DOUBLE PRECISION,
    ship         DOUBLE PRECISION,
    free_thr     DOUBLE PRECISION,
    service      DOUBLE PRECISION,
    service_pct  DOUBLE PRECISION,
    v_amt        DOUBLE PRECISION,
    v_pct        DOUBLE PRECISION,
    v_cap        DOUBLE PRECISION,
    v_min        DOUBLE PRECISION,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Produk yang tampil ke pengguna = gold_products tanpa yang disembunyikan.
-- Seluruh halaman pengguna membaca v_products; halaman admin membaca gold_products.
CREATE OR REPLACE VIEW v_products AS
    SELECT p.* FROM gold_products p
    WHERE NOT EXISTS (SELECT 1 FROM hidden_products h WHERE h.product_id = p.product_id);