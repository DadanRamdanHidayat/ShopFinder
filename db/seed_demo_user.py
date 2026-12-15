"""Buat user demo (satu-satunya user aplikasi) + preferensi + contoh wishlist di Neon.

Pemakaian (dari root project, setelah db.load_gold):
    python -m db.seed_demo_user            # buat bila belum ada (aman dijalankan berulang)
    python -m db.seed_demo_user --reset    # timpa data user demo & isi ulang wishlist contoh
    python -m db.seed_demo_user --no-wishlist

Username mengikuti DEMO_USERNAME di .env (default: dadan). Kata sandi demo disimpan sebagai HASH
(werkzeug generate_password_hash). Akun ini opsional (contoh untuk demo): masuk di halaman Profil dengan
email di atas dan sandi ini. Ganti lewat DEMO_PASSWORD di .env bila perlu.

Contoh wishlist memakai harga tersimpan (added_price) yang sengaja berbeda dari harga sekarang
supaya status Harga Turun / Stabil / Naik langsung terlihat di halaman Wishlist.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

from common.config import ConfigError, DEMO_USERNAME, require_database_url  # noqa: E402

DEMO = {
    "full_name": "Dadan Ramdan",
    "email": "dadan.ramdan@gmail.com",
    "phone": "+62 812-3456-7890",
}
DEMO_PREFS = {
    "fav_categories": ["Elektronik", "Aksesoris"],
    "fav_marketplaces": ["tokopedia", "shopee"],
    "default_budget": 5_000_000,
    "min_rating": 4.5,
    "notif_price_drop": True,
    "notif_low_stock": True,
    "notif_recommend": True,
    "notif_voucher": False,
}
# (kategori Gold, pengali harga tersimpan) -> status: turun, turun, stabil, naik
WISHLIST_PLAN = [("Audio", 1.20), ("Smartphone", 1.06), ("Keyboard & Mouse", 1.00), ("Smartwatch", 0.95)]


def seed(reset=False, with_wishlist=True):
    url = require_database_url()
    password = os.getenv("DEMO_PASSWORD") or "ShopFinder2026"
    with psycopg.connect(url, prepare_threshold=None, connect_timeout=15) as conn:
        for t in ("users", "user_prefs", "wishlist", "gold_products"):
            if not conn.execute("SELECT to_regclass(%s)", (t,)).fetchone()[0]:
                raise RuntimeError(f"Tabel {t} belum ada. Jalankan dulu: python -m db.load_gold")

        row = conn.execute("SELECT user_id FROM users WHERE username = %s", (DEMO_USERNAME,)).fetchone()
        created = row is None
        with conn.transaction():
            if created:
                row = conn.execute(
                    """INSERT INTO users (username, full_name, email, phone, password_hash)
                       VALUES (%s, %s, %s, %s, %s) RETURNING user_id""",
                    (DEMO_USERNAME, DEMO["full_name"], DEMO["email"], DEMO["phone"],
                     generate_password_hash(password))).fetchone()
            elif reset:
                conn.execute(
                    """UPDATE users SET full_name = %s, email = %s, phone = %s, password_hash = %s, updated_at = now()
                       WHERE user_id = %s""",
                    (DEMO["full_name"], DEMO["email"], DEMO["phone"], generate_password_hash(password), row[0]))
            user_id = row[0]

            if created or reset:
                conn.execute(
                    """INSERT INTO user_prefs (user_id, fav_categories, fav_marketplaces, default_budget, min_rating,
                                               notif_price_drop, notif_low_stock, notif_recommend, notif_voucher)
                       VALUES (%(u)s, %(fav_categories)s, %(fav_marketplaces)s, %(default_budget)s, %(min_rating)s,
                               %(notif_price_drop)s, %(notif_low_stock)s, %(notif_recommend)s, %(notif_voucher)s)
                       ON CONFLICT (user_id) DO UPDATE SET
                           fav_categories = EXCLUDED.fav_categories, fav_marketplaces = EXCLUDED.fav_marketplaces,
                           default_budget = EXCLUDED.default_budget, min_rating = EXCLUDED.min_rating,
                           notif_price_drop = EXCLUDED.notif_price_drop, notif_low_stock = EXCLUDED.notif_low_stock,
                           notif_recommend = EXCLUDED.notif_recommend, notif_voucher = EXCLUDED.notif_voucher,
                           updated_at = now()""",
                    {"u": user_id, **DEMO_PREFS})

            n_wish = 0
            if with_wishlist:
                have = conn.execute("SELECT count(*) FROM wishlist WHERE user_id = %s", (user_id,)).fetchone()[0]
                if reset:
                    conn.execute("DELETE FROM wishlist WHERE user_id = %s", (user_id,))
                    have = 0
                if have == 0:
                    for category, factor in WISHLIST_PLAN:
                        pick = conn.execute(
                            """SELECT p.product_id, o.total FROM gold_products p
                               JOIN gold_offers o ON o.product_id = p.product_id AND o.rank_total = 1 AND o.stock > 0
                               WHERE p.category = %s AND o.rating >= 4.5 AND p.n_offers >= 2
                               ORDER BY o.reviews DESC, p.product_id LIMIT 1""", (category,)).fetchone()
                        if not pick:
                            continue
                        conn.execute(
                            """INSERT INTO wishlist (user_id, product_id, added_price) VALUES (%s, %s, %s)
                               ON CONFLICT (user_id, product_id) DO NOTHING""",
                            (user_id, pick[0], round(pick[1] * factor)))
                        n_wish += 1

    print(f"User demo '{DEMO_USERNAME}' (id {user_id}): {'dibuat' if created else ('ditimpa' if reset else 'sudah ada')}.")
    if with_wishlist:
        print(f"Wishlist contoh: {n_wish} produk ditambahkan.")
    print("Data SIMULASI. Masuk lewat halaman Profil dengan email di atas dan DEMO_PASSWORD; kata sandi disimpan sebagai hash.")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Seed user demo ShopFinder")
    ap.add_argument("--reset", action="store_true", help="timpa data user demo & isi ulang wishlist contoh")
    ap.add_argument("--no-wishlist", action="store_true", help="jangan buat wishlist contoh")
    args = ap.parse_args(argv)
    try:
        seed(reset=args.reset, with_wishlist=not args.no_wishlist)
    except (ConfigError, RuntimeError) as e:
        print("ERROR:", e, file=sys.stderr)
        return 1
    except psycopg.Error as e:
        print("ERROR database:", e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())