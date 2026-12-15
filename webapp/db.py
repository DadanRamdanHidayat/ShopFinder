"""Akses database PostgreSQL (Neon) untuk webapp.

Satu ConnectionPool untuk seluruh aplikasi, dibuka saat query pertama.
Helper:
    q(sql, args)        -> list[dict]      banyak baris
    q1(sql, args)       -> dict | None     satu baris
    scalar(sql, args)   -> nilai kolom pertama baris pertama (atau None)
    execute(sql, args)  -> int             jumlah baris terpengaruh (INSERT/UPDATE/DELETE)
    transaction()       -> context manager koneksi untuk beberapa perintah sekaligus

Placeholder memakai gaya psycopg: %s atau %(nama)s.
"""
import atexit
import threading
import time
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

from common.config import DATABASE_URL, DB_POOL_MIN, DB_POOL_MAX, require_database_url

_pool = None
_lock = threading.Lock()
_down_until = 0.0          # setelah gagal konek, request berikutnya gagal cepat selama beberapa detik
_FAIL_FAST_SECONDS = 5


class DatabaseUnavailable(RuntimeError):
    """Database tidak bisa dihubungi (Neon mati / URL salah / jaringan)."""


def get_pool():
    global _pool
    if _pool is None:
        with _lock:
            if _pool is None:
                url = require_database_url()
                _pool = ConnectionPool(
                    conninfo=url,
                    min_size=DB_POOL_MIN,
                    max_size=DB_POOL_MAX,
                    # prepare_threshold=None: aman di PgBouncer (host -pooler) Neon.
                    kwargs={"row_factory": dict_row, "prepare_threshold": None,
                            "autocommit": True, "connect_timeout": 15},
                    # Neon bisa memutus koneksi idle (scale to zero) -> cek sebelum dipinjam.
                    check=ConnectionPool.check_connection,
                    max_idle=120,
                    timeout=10,
                    name="shopfinder",
                    open=False,
                )
                _pool.open(wait=False)
                atexit.register(close_pool)
    return _pool


def close_pool():
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def _conn():
    global _down_until
    if time.monotonic() < _down_until:
        raise DatabaseUnavailable("Tidak bisa terhubung ke database Neon (baru saja gagal, coba lagi sebentar).")
    try:
        with get_pool().connection() as conn:
            yield conn
    except PoolTimeout as e:
        _down_until = time.monotonic() + _FAIL_FAST_SECONDS
        raise DatabaseUnavailable("Tidak bisa terhubung ke database Neon (timeout).") from e


def q(sql, args=None):
    """Jalankan SELECT, kembalikan semua baris sebagai list of dict."""
    with _conn() as conn:
        return conn.execute(sql, args).fetchall()


def q1(sql, args=None):
    """Jalankan SELECT, kembalikan baris pertama (dict) atau None."""
    with _conn() as conn:
        return conn.execute(sql, args).fetchone()


def scalar(sql, args=None, default=None):
    """Kembalikan nilai kolom pertama dari baris pertama."""
    row = q1(sql, args)
    if not row:
        return default
    return next(iter(row.values()))


def execute(sql, args=None, returning=False):
    """Jalankan INSERT/UPDATE/DELETE (autocommit).

    returning=True -> kembalikan baris pertama hasil RETURNING (dict) atau None.
    Selain itu kembalikan jumlah baris yang terpengaruh.
    """
    with _conn() as conn:
        cur = conn.execute(sql, args)
        if returning:
            return cur.fetchone()
        return cur.rowcount


@contextmanager
def transaction():
    """Beberapa perintah dalam satu transaksi:

        with transaction() as conn:
            conn.execute("DELETE ...", (...))
            conn.execute("INSERT ...", (...))
    """
    with _conn() as conn:
        with conn.transaction():
            yield conn


def gold_meta():
    """Semua isi gold_meta sebagai dict {key: value}."""
    return {r["key"]: r["value"] for r in q("SELECT key, value FROM gold_meta")}


def ping():
    """True bila database bisa dihubungi (untuk health check)."""
    try:
        return scalar("SELECT 1") == 1
    except Exception:
        return False


def init_app(app):
    """Daftarkan info DB ke app Flask (dipanggil dari app.py)."""
    app.config.setdefault("DATABASE_CONFIGURED", bool(DATABASE_URL))
    return app
