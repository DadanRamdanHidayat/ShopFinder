"""Halaman Profil (/profil) + autentikasi customer.

Tamu (belum login) melihat form Masuk / Daftar; user yang sudah login melihat profilnya.

    GET  /profil                  profil (login) atau form Masuk/Daftar (tamu); ?next=/tujuan
    GET  /api/auth/captcha        soal verifikasi baru {question: "8 + 1"}
    POST /api/auth/daftar         {full_name, email, password, captcha, website(honeypot), next}
    POST /api/auth/masuk          {email, password, next}
    POST /api/profil/akun         {full_name, email, phone, password?}        (login)
    POST /api/profil/preferensi   {fav_categories[], fav_marketplaces[], ...} (login)
    POST /profil/keluar           logout, kembali ke Home
"""
from flask import Blueprint, jsonify, redirect, render_template, request, session

from webapp.auth import current_user, current_user_id, login_required
from webapp.services import accounts, profile
from webapp.services.wishlist import price_drop_count
from webapp.services.categories import STORE_LABELS, UI_CATEGORIES

bp = Blueprint("profil", __name__)

LOGIN_LIMIT = (8, 600)       # 8 percobaan / 10 menit per IP+email
REGISTER_LIMIT = (10, 3600)  # 10 pendaftaran / jam per IP


def _ip():
    return request.remote_addr or "?"


@bp.get("/profil")
def index():
    if current_user() is None:
        nxt = accounts.safe_next(request.args.get("next"), default="/")
        return render_template(
            "profil_tamu.html",
            page="profil",
            next_url=nxt,
            feature=accounts.feature_for(nxt),
            tab="daftar" if request.args.get("tab") == "daftar" else "masuk",
        )
    data = profile.get_profile(current_user_id())
    return render_template(
        "profil.html",
        page="profil",
        pf=data,
        ui_categories=UI_CATEGORIES,
        store_labels=STORE_LABELS,
        password_dummy=profile.PASSWORD_DUMMY,
    )


# ---------------------------------------------------------------------------
# Autentikasi
# ---------------------------------------------------------------------------
@bp.get("/api/auth/captcha")
def api_captcha():
    return jsonify(ok=True, question=accounts.new_captcha(session))


@bp.post("/api/auth/daftar")
def api_daftar():
    body = request.get_json(silent=True) or {}
    if accounts.rate_limited(("daftar", _ip()), *REGISTER_LIMIT):
        return jsonify(ok=False, error="Terlalu banyak percobaan. Coba lagi beberapa saat lagi."), 429
    ok, errors, user_id = accounts.register(body, session)
    if not ok:
        # soal captcha selalu dibuang setelah dicoba -> kirim soal baru supaya form bisa lanjut
        return jsonify(ok=False, error=next(iter(errors.values())), errors=errors,
                       captcha=accounts.new_captcha(session)), 422
    accounts.start_session(session, user_id)
    return jsonify(ok=True, next=accounts.safe_next(body.get("next")))


@bp.post("/api/auth/masuk")
def api_masuk():
    body = request.get_json(silent=True) or {}
    email = str(body.get("email", "")).strip().lower()
    key = ("masuk", _ip(), email)
    if accounts.rate_limited(key, *LOGIN_LIMIT):
        return jsonify(ok=False, error="Terlalu banyak percobaan masuk. Coba lagi dalam beberapa menit."), 429
    try:
        user_id = accounts.authenticate(email, body.get("password"))
    except accounts.AccountDisabled:
        return jsonify(ok=False, error=accounts.DISABLED_ERROR), 403
    if user_id is None:
        return jsonify(ok=False, error=accounts.GENERIC_LOGIN_ERROR), 422
    accounts.clear_hits(key)
    accounts.start_session(session, user_id)
    return jsonify(ok=True, next=accounts.safe_next(body.get("next")))


@bp.post("/profil/keluar")
def keluar():
    session.clear()
    return redirect("/", code=303)


# ---------------------------------------------------------------------------
# Profil (khusus yang sudah login)
# ---------------------------------------------------------------------------
@bp.post("/api/profil/akun")
@login_required
def api_akun():
    ok, errors, user = profile.update_account(current_user_id(), request.get_json(silent=True) or {})
    if not ok:
        return jsonify(ok=False, error=next(iter(errors.values())), errors=errors), 422
    return jsonify(ok=True, user=user)


@bp.post("/api/profil/preferensi")
@login_required
def api_prefs():
    ok, errors, prefs = profile.update_prefs(current_user_id(), request.get_json(silent=True) or {})
    if not ok:
        return jsonify(ok=False, error=next(iter(errors.values())), errors=errors), 422
    return jsonify(ok=True, prefs=prefs, notif_count=price_drop_count(current_user_id()))