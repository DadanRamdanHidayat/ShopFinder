"""Load awal data Gold dari data/gold/gold.db (SQLite) ke PostgreSQL Neon.

Pemakaian (dari root project):
    python -m db.load_gold                 # buat skema + index bila belum ada, lalu ganti isi tabel Gold
    python -m db.load_gold --sqlite PATH   # pakai file gold.db lain
    python -m db.load_gold --recreate      # DROP tabel gold_* lalu buat ulang (tabel users/wishlist aman)
    python -m db.load_gold --schema-only   # hanya jalankan schema.sql + indexes.sql

Seluruh penggantian isi Gold berjalan dalam SATU transaksi: kalau gagal di tengah,
data lama di Neon tetap utuh. Tabel users, user_prefs, dan wishlist tidak disentuh.
"""
import argparse
import os
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg  # noqa: E402

from common.config import require_database_url, ConfigError  # noqa: E402
from common.paths import GOLD_DB  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_SQL = os.path.join(HERE, "schema.sql")
INDEXES_SQL = os.path.join(HERE, "indexes.sql")

# Urutan load; semua tabel Gold tanpa foreign key, jadi urutan bebas.
GOLD_TABLES = ["gold_stores", "gold_products", "gold_offers", "gold_timing", "gold_history", "gold_meta"]


def run_sql_file(conn, path):
    with open(path, encoding="utf-8") as f:
        conn.execute(f.read())


def apply_schema(conn):
    run_sql_file(conn, SCHEMA_SQL)
    run_sql_file(conn, INDEXES_SQL)


def pg_columns(conn, table):
    rows = conn.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = %s ORDER BY ordinal_position",
        (table,),
    ).fetchall()
    return [r[0] for r in rows]


def sqlite_columns(lite, table):
    return [r[1] for r in lite.execute(f"PRAGMA table_info({table})")]


def copy_table(conn, lite, table):
    """Salin satu tabel via COPY (jauh lebih cepat daripada INSERT per baris)."""
    src_cols = sqlite_columns(lite, table)
    if not src_cols:
        raise RuntimeError(f"Tabel {table} tidak ada di gold.db")
    dst_cols = set(pg_columns(conn, table))
    missing = [c for c in src_cols if c not in dst_cols]
    if missing:
        raise RuntimeError(f"Kolom {missing} di gold.db tidak ada di tabel Neon {table}; jalankan dengan --recreate")

    col_list = ", ".join(src_cols)
    n = 0
    with conn.cursor() as cur:
        with cur.copy(f"COPY {table} ({col_list}) FROM STDIN") as cp:
            for row in lite.execute(f"SELECT {col_list} FROM {table}"):
                cp.write_row(row)
                n += 1
    return n


def load(sqlite_path, recreate=False, schema_only=False):
    if not os.path.exists(sqlite_path):
        raise FileNotFoundError(f"gold.db tidak ditemukan: {sqlite_path}. Jalankan dulu: python -m pipeline.run")

    url = require_database_url()
    t0 = time.time()
    # prepare_threshold=None: aman lewat PgBouncer (host -pooler) Neon.
    with psycopg.connect(url, prepare_threshold=None, connect_timeout=15) as conn:
        with conn.transaction():
            if recreate:
                conn.execute("DROP VIEW IF EXISTS v_products")   # view bergantung pada gold_products
                conn.execute("DROP TABLE IF EXISTS " + ", ".join(GOLD_TABLES))
            apply_schema(conn)
        print("Skema & index siap.")
        if schema_only:
            return {}

        lite = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
        counts = {}
        try:
            with conn.transaction():
                conn.execute("TRUNCATE " + ", ".join(GOLD_TABLES))
                for t in GOLD_TABLES:
                    counts[t] = copy_table(conn, lite, t)
                    print(f"  {t:<14} {counts[t]:>6} baris")
        finally:
            lite.close()

        # Perbarui statistik planner supaya index langsung dipakai.
        conn.execute("ANALYZE " + ", ".join(GOLD_TABLES))
        conn.commit()

        # Verifikasi jumlah baris.
        for t, n in counts.items():
            got = conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            if got != n:
                raise RuntimeError(f"Verifikasi gagal untuk {t}: gold.db={n}, Neon={got}")
    print(f"Selesai dalam {time.time() - t0:.1f} detik. Data Gold (SIMULASI) sudah ada di Neon.")
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description="Load data/gold/gold.db ke PostgreSQL Neon")
    ap.add_argument("--sqlite", default=GOLD_DB, help="path gold.db (default: data/gold/gold.db)")
    ap.add_argument("--recreate", action="store_true", help="DROP lalu buat ulang tabel gold_*")
    ap.add_argument("--schema-only", action="store_true", help="hanya buat skema + index")
    args = ap.parse_args(argv)
    try:
        load(args.sqlite, recreate=args.recreate, schema_only=args.schema_only)
    except (ConfigError, FileNotFoundError) as e:
        print("ERROR:", e, file=sys.stderr)
        return 1
    except psycopg.Error as e:
        print("ERROR database:", e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())