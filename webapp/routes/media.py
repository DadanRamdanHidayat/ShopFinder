"""Gambar produk & logo marketplace dari data/images/ (hasil pipeline/images.py).

    /media/produk/P0001.svg
    /media/marketplace/shopee.svg

Template memakai media_url(path) dengan path seperti yang tersimpan di Gold
('images/produk/P0001.svg').
"""
import os

from flask import Blueprint, abort, send_from_directory, url_for

from common.paths import DATA

bp = Blueprint("media", __name__)

IMAGES_DIR = os.path.join(DATA, "images")
ALLOWED_DIRS = {"produk", "marketplace"}
ALLOWED_EXT = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
FALLBACK = "foto/produk_laptop.jpg"   # dipakai bila gambar produk tidak ada


@bp.get("/media/<folder>/<path:filename>")
def media(folder, filename):
    if folder not in ALLOWED_DIRS or os.path.splitext(filename)[1].lower() not in ALLOWED_EXT:
        abort(404)
    # send_from_directory menolak path traversal (../) secara otomatis.
    resp = send_from_directory(os.path.join(IMAGES_DIR, folder), filename, max_age=60 * 60 * 24)
    resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'"  # SVG aman
    return resp


@bp.app_template_global()
def media_url(path):
    """'images/produk/P0001.svg' -> '/media/produk/P0001.svg'. Kosong -> gambar cadangan statis."""
    if not path:
        return url_for("static", filename=FALLBACK)
    parts = str(path).replace("\\", "/").split("/")
    if parts and parts[0] == "images":
        parts = parts[1:]
    if len(parts) < 2 or parts[0] not in ALLOWED_DIRS:
        return url_for("static", filename=FALLBACK)
    return url_for("media.media", folder=parts[0], filename="/".join(parts[1:]))


@bp.app_template_global()
def store_logo_url(store, icon=False):
    """Logo marketplace: shopee -> /media/marketplace/shopee.svg (icon=True -> shopee_icon.svg)."""
    if not store:
        return ""
    return url_for("media.media", folder="marketplace", filename=f"{store}{'_icon' if icon else ''}.svg")
