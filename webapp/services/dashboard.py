"""Query & aksi dashboard admin (dipakai routes/admin.py): ringkasan, user, toko, produk.

Halaman admin membaca gold_products langsung (termasuk produk yang disembunyikan);
halaman pengguna membaca view v_products.
"""
import math
import secrets

from werkzeug.security import generate_password_hash

from db.overrides import FIELDS as STORE_FIELDS, apply_store
from webapp import db
from webapp.db import execute, q, q1, scalar, transaction
from webapp.services import profile, visitors

PAGE = 15


def pages(total, page, size=PAGE):
    n = max(1, math.ceil(total / size))
    return {"page": min(max(page, 1), n), "pages": n, "total": total, "size": size}


def like(text):
    text = (text or "").strip()[:60]
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# ---------------------------------------------------------------------------
# Ringkasan
# ---------------------------------------------------------------------------
def overview():
    users = q1("""SELECT count(*) FILTER (WHERE role = 'customer') AS customers,
                         count(*) FILTER (WHERE role = 'admin') AS admins,
                         count(*) FILTER (WHERE NOT is_active) AS inactive,
                         count(*) FILTER (WHERE role = 'customer'
                                          AND created_at >= now() - interval '7 days') AS new_7d
                  FROM users""")
    signups = q("""SELECT d::date AS day, count(u.user_id) AS n
                   FROM generate_series((now() AT TIME ZONE 'Asia/Jakarta')::date - 13,
                                        (now() AT TIME ZONE 'Asia/Jakarta')::date, interval '1 day') d
                   LEFT JOIN users u ON u.role = 'customer'
                        AND (u.created_at AT TIME ZONE 'Asia/Jakarta')::date = d::date
                   GROUP BY d ORDER BY d""")
    top = q("""SELECT p.product_id, p.title, p.brand, count(*) AS n
               FROM wishlist w JOIN gold_products p ON p.product_id = w.product_id
               GROUP BY p.product_id, p.title, p.brand
               ORDER BY n DESC, p.product_id LIMIT 5""")
    return {
        "guests": visitors.counts(),
        "users": users,
        "products": scalar("SELECT count(*) FROM gold_products"),
        "hidden": scalar("SELECT count(*) FROM hidden_products"),
        "offers": scalar("SELECT count(*) FROM gold_offers"),
        "wishlist": scalar("SELECT count(*) FROM wishlist"),
        "signups": [{"day": r["day"], "label": r["day"].strftime("%d/%m"), "n": r["n"]} for r in signups],
        "signup_max": max([r["n"] for r in signups] + [1]),
        "top_wishlist": top,
        "meta": db.gold_meta(),
        "db_ok": db.ping(),
    }


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------
class AdminError(ValueError):
    """Pesan aman ditampilkan ke admin."""


def list_users(search, page):
    where, args = "WHERE u.role = 'customer'", []
    if search:
        where += " AND (u.email ILIKE %s OR u.full_name ILIKE %s OR u.username ILIKE %s)"
        args += [like(search)] * 3
    total = scalar(f"SELECT count(*) FROM users u {where}", args)
    pg = pages(total, page)
    rows = q(f"""SELECT u.user_id, u.username, u.full_name, u.email, u.is_active, u.created_at,
                        (SELECT count(*) FROM wishlist w WHERE w.user_id = u.user_id) AS wishlist_n
                 FROM users u {where}
                 ORDER BY u.created_at DESC, u.user_id DESC LIMIT %s OFFSET %s""",
             args + [PAGE, (pg["page"] - 1) * PAGE])
    return rows, pg


def _customer(user_id):
    row = q1("SELECT user_id, role, email FROM users WHERE user_id = %s", (user_id,))
    if not row:
        raise AdminError("User tidak ditemukan.")
    if row["role"] != "customer":
        raise AdminError("Akun admin tidak bisa diubah dari dashboard.")
    return row


def set_user_active(user_id, active):
    _customer(user_id)
    execute("UPDATE users SET is_active = %s, updated_at = now() WHERE user_id = %s", (bool(active), user_id))


def delete_user(user_id):
    _customer(user_id)
    execute("DELETE FROM users WHERE user_id = %s", (user_id,))     # user_prefs & wishlist ikut terhapus (CASCADE)


def reset_user_password(user_id):
    """Buat sandi sementara; tampil sekali ke admin dan tidak disimpan dalam bentuk asli."""
    _customer(user_id)
    temp = secrets.token_urlsafe(9)
    execute("UPDATE users SET password_hash = %s, updated_at = now() WHERE user_id = %s",
            (generate_password_hash(temp), user_id))
    return temp


# ---------------------------------------------------------------------------
# Toko
# ---------------------------------------------------------------------------
# kunci -> (label, satuan di form, pengali dari nilai database ke nilai form)
STORE_FORM = {
    "trust": ("Trust score", "0–100", 1),
    "ship": ("Ongkir", "Rp", 1),
    "free_thr": ("Gratis ongkir mulai", "Rp", 1),
    "service": ("Biaya layanan tetap", "Rp", 1),
    "service_pct": ("Biaya layanan", "% dari harga", 100),
    "v_amt": ("Voucher nominal", "Rp", 1),
    "v_pct": ("Voucher persen", "% dari harga", 100),
    "v_cap": ("Maks. voucher persen", "Rp", 1),
    "v_min": ("Min. belanja voucher", "Rp", 1),
}
_STORE_MAX = {"trust": 100, "service_pct": 0.5, "v_pct": 0.9}


def list_stores():
    stores = q("SELECT * FROM gold_stores ORDER BY store")
    over = {r["store"]: r for r in q("SELECT * FROM store_overrides")}
    for s in stores:
        o = over.get(s["store"])
        s["changed"] = [k for k in STORE_FIELDS if o and o[k] is not None]
        s["updated_at"] = o["updated_at"] if o else None
        s["form"] = {k: round((s[k] or 0) * STORE_FORM[k][2], 2) for k in STORE_FIELDS}
    return stores


def save_store(store, data):
    """Simpan perubahan (hanya field yang berbeda dari nilai sekarang) lalu hitung ulang penawaran toko itu."""
    cur = q1("SELECT * FROM gold_stores WHERE store = %s", (store,))
    if not cur:
        raise AdminError("Toko tidak ditemukan.")
    changes = {}
    for k in STORE_FIELDS:
        raw = data.get(k)
        if raw in (None, ""):
            continue
        try:
            val = float(raw) / STORE_FORM[k][2]
        except (TypeError, ValueError):
            raise AdminError(f"{STORE_FORM[k][0]}: harus berupa angka.")
        if not math.isfinite(val) or val < 0 or val > _STORE_MAX.get(k, 1e9):
            raise AdminError(f"{STORE_FORM[k][0]}: nilai di luar batas.")
        if abs(val - (cur[k] or 0)) > 1e-9:
            changes[k] = val
    if not changes:
        return 0
    cols = list(changes)
    with transaction() as conn:
        conn.execute(
            f"INSERT INTO store_overrides (store, {', '.join(cols)}) VALUES (%s, {', '.join(['%s'] * len(cols))}) "
            f"ON CONFLICT (store) DO UPDATE SET {', '.join(f'{c} = EXCLUDED.{c}' for c in cols)}, updated_at = now()",
            [store, *changes.values()])
        merged = conn.execute("SELECT * FROM store_overrides WHERE store = %s", (store,)).fetchone()
        return apply_store(conn, store, merged)


def reset_store(store):
    execute("DELETE FROM store_overrides WHERE store = %s", (store,))


# ---------------------------------------------------------------------------
# Produk
# ---------------------------------------------------------------------------
def list_products(search, only_hidden, page):
    where, args = [], []
    if search:
        where.append("(p.title ILIKE %s OR p.brand ILIKE %s OR p.category ILIKE %s)")
        args += [like(search)] * 3
    if only_hidden:
        where.append("h.product_id IS NOT NULL")
    w = ("WHERE " + " AND ".join(where)) if where else ""
    base = f"FROM gold_products p LEFT JOIN hidden_products h ON h.product_id = p.product_id {w}"
    total = scalar(f"SELECT count(*) {base}", args)
    pg = pages(total, page)
    rows = q(f"""SELECT p.product_id, p.title, p.brand, p.category, p.n_offers, p.min_total,
                        (h.product_id IS NOT NULL) AS hidden, h.reason
                 {base} ORDER BY p.product_id LIMIT %s OFFSET %s""", args + [PAGE, (pg["page"] - 1) * PAGE])
    return rows, pg


def set_product_hidden(product_id, hidden, reason=None):
    if not scalar("SELECT 1 FROM gold_products WHERE product_id = %s", (product_id,)):
        raise AdminError("Produk tidak ditemukan.")
    if hidden:
        execute("""INSERT INTO hidden_products (product_id, reason) VALUES (%s, %s)
                   ON CONFLICT (product_id) DO UPDATE SET reason = EXCLUDED.reason""",
                (product_id, (reason or "").strip()[:120] or None))
    else:
        execute("DELETE FROM hidden_products WHERE product_id = %s", (product_id,))


# ---------------------------------------------------------------------------
# Data & pipeline
# ---------------------------------------------------------------------------
def data_stats():
    gold = {t: scalar(f"SELECT count(*) FROM {t}") for t in
            ("gold_products", "gold_offers", "gold_stores", "gold_timing", "gold_history")}
    fake = q1("""SELECT count(*) FILTER (WHERE fake = 1) AS fake_n,
                        count(*) FILTER (WHERE claimed_disc > 0) AS disc_n,
                        count(*) FILTER (WHERE stock = 0) AS out_n FROM gold_offers""")
    stores = q("SELECT store, name, trust, fake_rate, n, n_disc FROM gold_stores ORDER BY trust DESC")
    return {"gold": gold, "fake": fake, "stores": stores, "meta": db.gold_meta()}