"""Siapkan dashboard admin di Neon (aman dijalankan berulang):

    python -m db.admin_setup --email admin@contoh.com --name "Admin ShopFinder"
    python -m db.admin_setup --email admin@contoh.com --reset-password   # ganti sandi admin yang ada

1. Menjalankan schema.sql + indexes.sql (menambah kolom role/is_active dan tabel admin; data lama aman).
2. Membuat akun admin (atau menjadikan akun yang sudah ada sebagai admin).

Kata sandi dibaca dari variabel ADMIN_PASSWORD atau diminta lewat prompt (minimal 8 karakter).
Admin TIDAK bisa dibuat lewat form Daftar publik.
"""
import argparse
import getpass
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

from common.config import ConfigError, require_database_url  # noqa: E402
from db.load_gold import apply_schema  # noqa: E402

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


def _password(required):
    pw = os.getenv("ADMIN_PASSWORD") or ""
    if not pw and required:
        pw = getpass.getpass("Kata sandi admin (min. 8 karakter): ")
        if pw != getpass.getpass("Ulangi kata sandi: "):
            raise SystemExit("Kata sandi tidak sama.")
    if required and not 8 <= len(pw) <= 128:
        raise SystemExit("Kata sandi harus 8-128 karakter.")
    return pw


def setup(email, name, reset_password=False):
    email = email.strip().lower()
    if not EMAIL.match(email):
        raise SystemExit("Format email tidak valid.")
    with psycopg.connect(require_database_url(), prepare_threshold=None, connect_timeout=15) as conn:
        with conn.transaction():
            apply_schema(conn)
        print("Skema admin siap (kolom role/is_active, guest_visitors, hidden_products, store_overrides, v_products).")
        row = conn.execute("SELECT user_id, role FROM users WHERE lower(email) = %s", (email,)).fetchone()
        with conn.transaction():
            if row is None:
                pw = _password(required=True)
                username = re.sub(r"[^a-z0-9._-]", "", email.split("@")[0]) or "admin"
                if conn.execute("SELECT 1 FROM users WHERE lower(username) = %s", (username,)).fetchone():
                    username += "-admin"
                conn.execute(
                    """INSERT INTO users (username, full_name, email, password_hash, role)
                       VALUES (%s, %s, %s, %s, 'admin')""",
                    (username, name, email, generate_password_hash(pw)))
                conn.execute("INSERT INTO user_prefs (user_id) SELECT user_id FROM users WHERE lower(email) = %s "
                             "ON CONFLICT DO NOTHING", (email,))
                print(f"Admin dibuat: {email}")
            else:
                conn.execute("UPDATE users SET role = 'admin', is_active = TRUE, updated_at = now() WHERE user_id = %s",
                             (row[0],))
                if reset_password:
                    conn.execute("UPDATE users SET password_hash = %s WHERE user_id = %s",
                                 (generate_password_hash(_password(required=True)), row[0]))
                print(f"Akun {email} sekarang admin" + (" (sandi diganti)." if reset_password else "."))
    print("Masuk lewat halaman Profil, lalu buka /admin.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", required=True)
    ap.add_argument("--name", default="Admin ShopFinder")
    ap.add_argument("--reset-password", action="store_true")
    a = ap.parse_args()
    try:
        setup(a.email, a.name, a.reset_password)
    except ConfigError as e:
        sys.exit(str(e))