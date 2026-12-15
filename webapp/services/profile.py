"""Profil user demo: tabel users + user_prefs.

Kata sandi SELALU disimpan sebagai hash (werkzeug generate_password_hash) dan tidak pernah
dikirim kembali ke HTML; kolom password di halaman hanya berisi nilai dummy.
"""
import re

from psycopg.errors import UniqueViolation
from werkzeug.security import generate_password_hash

from webapp.db import execute, q1, scalar
from webapp.services import wishlist as wishlist_svc
from webapp.services.categories import UI_CATEGORIES, store_code
from webapp.services.recommend import MAX_BUDGET, RATING_OPTIONS

PASSWORD_DUMMY = "••••••••••"     # nilai yang tampil di HTML (bukan password asli)
MIN_PASSWORD = 8
MAX_PASSWORD = 128
STORES = ("tokopedia", "shopee", "lazada", "tiktok")
NOTIF_FIELDS = ("notif_price_drop", "notif_low_stock", "notif_recommend", "notif_voucher")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
_PHONE = re.compile(r"^\+?[0-9][0-9\s\-().]{5,19}$")
_MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
           "Oktober", "November", "Desember"]

DEFAULT_PREFS = {
    "fav_categories": [], "fav_marketplaces": [], "default_budget": 5_000_000, "min_rating": 4.5,
    "notif_price_drop": True, "notif_low_stock": True, "notif_recommend": True, "notif_voucher": False,
}


def member_since(dt):
    return f"{_MONTHS[dt.month - 1]} {dt.year}" if dt else "-"


def get_profile(user_id):
    """Dict: user, prefs (selalu lengkap), wishlist_count, member_since."""
    user = q1("SELECT user_id, username, full_name, email, phone, created_at FROM users WHERE user_id = %s", (user_id,))
    if not user:
        return None
    prefs = dict(DEFAULT_PREFS)
    row = q1("SELECT * FROM user_prefs WHERE user_id = %s", (user_id,))
    if row:
        prefs.update({k: row[k] for k in DEFAULT_PREFS})
    prefs["default_budget"] = int(prefs["default_budget"])
    return {
        "user": user,
        "prefs": prefs,
        "wishlist_count": wishlist_svc.count(user_id),
        "member_since": member_since(user["created_at"]),
    }


# ---------------------------------------------------------------------------
# Akun
# ---------------------------------------------------------------------------
def update_account(user_id, data):
    """Validasi + simpan. Return (ok, errors{field: pesan}, user_dict|None).

    data: full_name, email, phone, password (opsional; kosong/dummy = tidak diubah).
    """
    errors = {}
    name = " ".join(str(data.get("full_name", "")).split())
    email = str(data.get("email", "")).strip()
    phone = str(data.get("phone", "")).strip()
    password = data.get("password") or ""

    if not 2 <= len(name) <= 80:
        errors["full_name"] = "Nama lengkap 2–80 karakter."
    if not _EMAIL.match(email) or len(email) > 120:
        errors["email"] = "Format email tidak valid."
    elif scalar("SELECT 1 FROM users WHERE lower(email) = lower(%s) AND user_id <> %s", (email, user_id)):
        errors["email"] = "Email sudah dipakai akun lain."
    if phone and not _PHONE.match(phone):
        errors["phone"] = "Nomor telepon tidak valid."
    change_pw = bool(password) and password != PASSWORD_DUMMY
    if change_pw and not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        errors["password"] = f"Kata sandi minimal {MIN_PASSWORD} karakter."
    if errors:
        return False, errors, None

    try:
        if change_pw:
            execute("""UPDATE users SET full_name = %s, email = %s, phone = %s, password_hash = %s, updated_at = now()
                       WHERE user_id = %s""",
                    (name, email, phone or None, generate_password_hash(password), user_id))
        else:
            execute("""UPDATE users SET full_name = %s, email = %s, phone = %s, updated_at = now()
                       WHERE user_id = %s""", (name, email, phone or None, user_id))
    except UniqueViolation:
        return False, {"email": "Email sudah dipakai akun lain."}, None
    return True, {}, {"full_name": name, "email": email, "phone": phone, "password_changed": change_pw}


# ---------------------------------------------------------------------------
# Preferensi
# ---------------------------------------------------------------------------
def update_prefs(user_id, data):
    """Validasi + UPSERT user_prefs. Return (ok, errors, prefs)."""
    errors = {}
    cats = [c for c in dict.fromkeys(data.get("fav_categories") or []) if c in UI_CATEGORIES]
    stores = list(dict.fromkeys(filter(None, (store_code(s) for s in (data.get("fav_marketplaces") or [])))))
    try:
        budget = int(float(data.get("default_budget")))
        if not 1 <= budget <= MAX_BUDGET:
            raise ValueError
    except (TypeError, ValueError):
        errors["default_budget"] = "Budget harus berupa angka lebih dari 0."
        budget = None
    try:
        rating = float(data.get("min_rating"))
        if rating not in RATING_OPTIONS:
            raise ValueError
    except (TypeError, ValueError):
        errors["min_rating"] = "Rating minimal tidak valid."
        rating = None
    if errors:
        return False, errors, None

    notif = {f: bool(data.get(f)) for f in NOTIF_FIELDS}
    execute("""
        INSERT INTO user_prefs (user_id, fav_categories, fav_marketplaces, default_budget, min_rating,
                                notif_price_drop, notif_low_stock, notif_recommend, notif_voucher, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, now())
        ON CONFLICT (user_id) DO UPDATE SET
            fav_categories = EXCLUDED.fav_categories, fav_marketplaces = EXCLUDED.fav_marketplaces,
            default_budget = EXCLUDED.default_budget, min_rating = EXCLUDED.min_rating,
            notif_price_drop = EXCLUDED.notif_price_drop, notif_low_stock = EXCLUDED.notif_low_stock,
            notif_recommend = EXCLUDED.notif_recommend, notif_voucher = EXCLUDED.notif_voucher,
            updated_at = now()
    """, (user_id, cats, stores, budget, rating, notif["notif_price_drop"], notif["notif_low_stock"],
          notif["notif_recommend"], notif["notif_voucher"]))
    return True, {}, {"fav_categories": cats, "fav_marketplaces": stores, "default_budget": budget,
                      "min_rating": rating, **notif}
