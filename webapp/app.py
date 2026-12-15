"""ShopFinder - aplikasi Flask (UI Jinja + PostgreSQL Neon).

Jalankan (dari root project):
    python -m webapp.app            # mode development, http://127.0.0.1:5000
    python run_app.py               # mode biasa / hasil build .exe

Semua data produk & harga adalah SIMULASI.
"""
import logging
import os
import secrets
import sys
import time
from datetime import timedelta

from flask import Flask, abort, jsonify, render_template, request, session, send_from_directory

from common.config import (ConfigError, DATA_NOTE, SECRET_KEY, SECRET_KEY_IS_RANDOM, DATABASE_URL)
from webapp import db
from webapp.services import visitors
from webapp.routes import NAV_ITEMS, path_for, register_routes

log = logging.getLogger("shopfinder")

# Lokasi templates/static: di dalam bundle PyInstaller (sys._MEIPASS) atau folder webapp/.
if getattr(sys, "frozen", False):
    WEBAPP_DIR = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), "webapp")
else:
    WEBAPP_DIR = os.path.dirname(os.path.abspath(__file__))

TEMPLATE_DIR = os.path.join(WEBAPP_DIR, "templates")
STATIC_DIR = os.path.join(WEBAPP_DIR, "static")

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_META_TTL = 60            # detik; gold_meta jarang berubah
_meta_cache = {"at": 0.0, "data": {}}


# ---------------------------------------------------------------------------
# Format angka (filter Jinja)
# ---------------------------------------------------------------------------
def _thousands(n):
    return f"{int(round(n)):,}".replace(",", ".")


def rupiah(value, prefix="Rp"):
    """1234567 -> 'Rp 1.234.567' (format sama seperti UI)."""
    if value is None or value == "":
        return "-"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    sign = "-" if v < 0 else ""
    return f"{sign}{prefix} {_thousands(abs(v))}"


def angka(value):
    """1234567 -> '1.234.567'."""
    try:
        return _thousands(float(value))
    except (TypeError, ValueError):
        return "-"


def ringkas(value):
    """Angka ringkas gaya marketplace: 950 -> '950', 1250 -> '1,2rb', 3400000 -> '3,4jt'."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "0"
    for limit, suffix in ((1e9, "M"), (1e6, "jt"), (1e3, "rb")):
        if abs(v) >= limit:
            s = f"{v / limit:.1f}".rstrip("0").rstrip(".")
            return s.replace(".", ",") + suffix
    return str(int(v))


def persen(value, digits=0):
    """0.237 atau 23.7 -> '24%'. Nilai <= 1 dianggap rasio."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "-"
    if -1 <= v <= 1:
        v *= 100
    return f"{v:.{digits}f}%".replace(".", ",")


def desimal(value, digits=1):
    """4.85 -> '4,9' (rating)."""
    try:
        return f"{float(value):.{digits}f}".replace(".", ",")
    except (TypeError, ValueError):
        return "-"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def get_gold_meta():
    """gold_meta di-cache sebentar supaya tidak query tiap request."""
    now = time.time()
    if now - _meta_cache["at"] > _META_TTL:
        try:
            _meta_cache["data"] = db.gold_meta()
        except Exception as e:  # noqa: BLE001 - navbar/footer tidak boleh menjatuhkan halaman
            log.warning("gold_meta tidak bisa dibaca: %s", e)
            _meta_cache["data"] = _meta_cache["data"] or {}
        _meta_cache["at"] = now
    return _meta_cache["data"]


def csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = session["csrf_token"] = secrets.token_urlsafe(32)
    return token


def _wants_json():
    return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json"


def _notif_count():
    """Jumlah produk wishlist yang harganya sekarang turun dibanding saat disimpan."""
    from webapp.auth import current_user_id
    from webapp.services.wishlist import price_drop_count
    return price_drop_count(current_user_id())


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------
def create_app():
    app = Flask(__name__, template_folder=TEMPLATE_DIR, static_folder=STATIC_DIR, static_url_path="/static")
    app.config.update(
        SECRET_KEY=SECRET_KEY,
        SESSION_COOKIE_NAME="shopfinder_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        MAX_CONTENT_LENGTH=1 * 1024 * 1024,
        JSON_SORT_KEYS=False,
        SEND_FILE_MAX_AGE_DEFAULT=timedelta(hours=12),
        TEMPLATES_AUTO_RELOAD=not getattr(sys, "frozen", False),
    )
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    if SECRET_KEY_IS_RANDOM:
        log.warning("SECRET_KEY tidak diisi di .env; session akan hilang setiap aplikasi restart.")
    if not DATABASE_URL:
        log.warning("DATABASE_URL belum diisi; halaman yang butuh database akan menampilkan pesan error.")

    # ----- Jinja -----
    app.jinja_env.filters.update(rupiah=rupiah, angka=angka, ringkas=ringkas, persen=persen, desimal=desimal)
    app.jinja_env.trim_blocks = False
    app.jinja_env.lstrip_blocks = False
    asset_version = str(int(time.time())) if not getattr(sys, "frozen", False) else "1"

    @app.context_processor
    def inject_globals():
        page = None
        if request.blueprint:
            page = {"bandingkan": "perbandingan"}.get(request.blueprint, request.blueprint)
        ctx = {
            "page": page,
            "nav_items": NAV_ITEMS,
            "url_for_path": path_for,
            "csrf_token": csrf_token,
            "data_note": DATA_NOTE,
            "asset_version": asset_version,
            "current_user": None,
            "notif_count": 0,
        }
        meta = get_gold_meta()
        ctx["data_note"] = meta.get("note") or DATA_NOTE
        ctx["data_generated"] = meta.get("generated_at")
        ctx["gold_meta"] = meta
        try:
            from webapp.auth import current_user
            ctx["current_user"] = current_user()
            ctx["notif_count"] = _notif_count()
        except Exception as e:  # noqa: BLE001 - navbar tetap tampil walau DB/user bermasalah
            log.debug("context user dilewati: %s", e)
        return ctx

    # ----- CSRF sederhana untuk form & fetch -----
    @app.before_request
    def check_csrf():
        if request.method in UNSAFE_METHODS:
            sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
            if not sent or not secrets.compare_digest(sent, session.get("csrf_token", "")):
                abort(400, description="Token keamanan (CSRF) tidak valid. Muat ulang halaman lalu coba lagi.")

    # ----- Routes -----
    register_routes(app)

    @app.get("/favicon.ico")
    def favicon():
        return send_from_directory(os.path.join(STATIC_DIR, "foto"), "favicon.ico", mimetype="image/vnd.microsoft.icon")

    @app.get("/healthz")
    def healthz():
        ok = db.ping()
        return jsonify(ok=ok, database="up" if ok else "down", routes=app.config.get("SF_ROUTES", [])), (200 if ok else 503)

    # ----- Error handling -----
    def render_error(code, title, message, icon="circle-alert", hint=None):
        if _wants_json():
            return jsonify(ok=False, error=message), code
        return render_template("error.html", page="error", code=code, title=title,
                               message=message, icon=icon, hint=hint), code

    @app.errorhandler(400)
    def bad_request(e):
        return render_error(400, "Permintaan tidak valid", getattr(e, "description", None) or "Permintaan tidak valid.")

    @app.errorhandler(404)
    def not_found(e):
        return render_error(404, "Halaman tidak ditemukan",
                            "Halaman atau produk yang Anda cari tidak ada. Mungkin data Gold sudah dibangun ulang.",
                            icon="search-x")

    @app.errorhandler(405)
    def not_allowed(e):
        return render_error(405, "Metode tidak diizinkan", "Aksi ini tidak didukung untuk alamat tersebut.")

    @app.errorhandler(db.DatabaseUnavailable)
    def db_down(e):
        return render_error(503, "Database tidak dapat dihubungi", str(e), icon="database-zap",
                            hint="Periksa koneksi internet dan DATABASE_URL Neon di file .env, lalu muat ulang.")

    @app.errorhandler(ConfigError)
    def config_error(e):
        return render_error(503, "Konfigurasi belum lengkap", str(e), icon="settings")

    @app.errorhandler(500)
    def server_error(e):
        original = getattr(e, "original_exception", None)
        if isinstance(original, (db.DatabaseUnavailable, ConfigError)):
            return (db_down if isinstance(original, db.DatabaseUnavailable) else config_error)(original)
        log.exception("Kesalahan server: %s", original or e)
        return render_error(500, "Terjadi kesalahan", "Maaf, terjadi kesalahan pada server. Silakan coba lagi.")

    @app.after_request
    def count_guest(resp):
        """Catat tamu baru (belum login, belum punya cookie) sekali saja; gagal diam-diam agar halaman tetap jalan."""
        try:
            if not session.get("user_id") and visitors.wants_count(request, resp):
                guest_id = visitors.record_new_guest(request.remote_addr or "?")
                if guest_id:
                    resp.set_cookie(visitors.COOKIE, guest_id, max_age=visitors.COOKIE_MAX_AGE,
                                    httponly=True, samesite="Lax")
        except Exception as e:  # noqa: BLE001
            log.debug("penghitung tamu dilewati: %s", e)
        return resp

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return resp

    db.init_app(app)
    return app


app = create_app()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=True)