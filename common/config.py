"""Konfigurasi terpusat ShopFinder.

Membaca file .env di root project (atau di samping .exe hasil PyInstaller)
lalu menyediakan nilai siap pakai untuk pipeline, loader, dan webapp.

Variabel .env:
    DATABASE_URL   connection string Neon (host -pooler, sslmode=require)   [wajib untuk app & loader]
    SECRET_KEY     kunci session Flask                                        [disarankan]
    DB_POOL_MIN    jumlah koneksi minimum pool (default 1)
    DB_POOL_MAX    jumlah koneksi maksimum pool (default 5)
    DEMO_USERNAME  username user demo (default 'dadan')
    PAGE_SIZE      jumlah produk per halaman di /cari (default 12)
"""
import os
import secrets
import warnings
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from dotenv import load_dotenv

from common.paths import ROOT

ENV_FILE = os.path.join(ROOT, ".env")
load_dotenv(ENV_FILE, override=False)   # variabel environment sistem tetap menang


class ConfigError(RuntimeError):
    """Konfigurasi wajib tidak ada / salah."""


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def normalize_db_url(url):
    """Pastikan sslmode=require ada (wajib untuk Neon) dan beri peringatan bila bukan host -pooler."""
    if not url:
        return url
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.setdefault("sslmode", "require")
    host = parts.hostname or ""
    if "neon.tech" in host and "-pooler" not in host:
        warnings.warn("DATABASE_URL bukan host '-pooler' Neon; disarankan memakai connection string pooled.",
                      stacklevel=2)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


DATABASE_URL = normalize_db_url(os.getenv("DATABASE_URL", "").strip())

_secret = os.getenv("SECRET_KEY", "").strip()
SECRET_KEY_IS_RANDOM = not _secret
SECRET_KEY = _secret or secrets.token_hex(32)   # tanpa SECRET_KEY, session hilang tiap restart

DB_POOL_MIN = max(_int("DB_POOL_MIN", 1), 0)
DB_POOL_MAX = max(_int("DB_POOL_MAX", 5), DB_POOL_MIN or 1)
DEMO_USERNAME = os.getenv("DEMO_USERNAME", "dadan").strip() or "dadan"
PAGE_SIZE = max(_int("PAGE_SIZE", 12), 1)

DATA_NOTE = "DATA SIMULASI - bukan data resmi Shopee/Tokopedia/TikTok Shop/Lazada"


def require_database_url():
    """Kembalikan DATABASE_URL atau hentikan dengan pesan yang jelas."""
    if not DATABASE_URL:
        raise ConfigError(
            "DATABASE_URL belum diisi. Salin .env.example menjadi .env lalu isi connection string Neon "
            "(host -pooler, ?sslmode=require). Lokasi .env yang dicari: " + ENV_FILE
        )
    return DATABASE_URL
