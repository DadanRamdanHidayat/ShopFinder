"""Sesi pengguna (customer).

Pengunjung tanpa akun (tamu) hanya boleh membuka Home dan Cari Produk. Perbandingan, Rekomendasi,
Wishlist, dan Profil membutuhkan akun yang dibuat/masuk lewat halaman /profil.
user_id disimpan di session Flask setelah login (lihat services/accounts.py).
"""
from functools import wraps
from urllib.parse import quote

from flask import g, jsonify, redirect, render_template, request, session

from webapp.db import q1

_USER_COLS = "user_id, username, full_name, email, phone, role, is_active, created_at, updated_at"


def _load_user_by_id(user_id):
    return q1(f"SELECT {_USER_COLS} FROM users WHERE user_id = %s", (user_id,))


def current_user():
    """User yang sedang login (dict) atau None untuk tamu. Di-cache per request."""
    if "sf_user" in g:
        return g.sf_user
    user = None
    uid = session.get("user_id")
    if uid:
        user = _load_user_by_id(uid)
        if user is None or not user["is_active"]:   # dihapus / dinonaktifkan admin -> sesi tidak berlaku lagi
            session.pop("user_id", None)
            user = None
    g.sf_user = user
    return user


def current_user_id():
    user = current_user()
    return user["user_id"] if user else None


def refresh_current_user():
    """Buang cache per request (dipakai setelah profil diubah)."""
    g.pop("sf_user", None)
    return current_user()


def login_url(next_path=None):
    return "/profil" + (f"?next={quote(next_path, safe='/')}" if next_path else "")


def _wants_json():
    return request.path.startswith("/api/") or request.path.endswith("/hasil")


def login_required(view):
    """Tamu: halaman -> dialihkan ke /profil (Masuk/Daftar) lalu kembali ke tujuan; API -> JSON 401."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            target = request.full_path.rstrip("?")
            if _wants_json():
                return jsonify(ok=False, error="Silakan masuk atau buat akun terlebih dahulu.",
                               login_url=login_url()), 401
            return redirect(login_url(target), code=302)
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    """Hanya admin. Tamu -> ke /profil; customer -> 403."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            if _wants_json():
                return jsonify(ok=False, error="Silakan masuk terlebih dahulu.", login_url=login_url()), 401
            return redirect(login_url(request.full_path.rstrip("?")), code=302)
        if user["role"] != "admin":
            if _wants_json():
                return jsonify(ok=False, error="Hanya admin yang boleh melakukan ini."), 403
            return render_template("error.html", page="error", code=403, icon="shield-x",
                                   title="Khusus admin",
                                   message="Akun Anda tidak memiliki akses ke halaman ini."), 403
        return view(*args, **kwargs)
    return wrapper