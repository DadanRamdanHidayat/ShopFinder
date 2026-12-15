"""Daftar & masuk akun customer.

- Daftar memakai email + kata sandi + captcha hitung sederhana ("8 + 1") untuk menyaring bot.
- Captcha dibuat di server. Jawaban TIDAK dikirim ke browser: di session hanya disimpan HMAC
  (nonce + jawaban) bertanda kedaluwarsa, jadi isi cookie tidak membocorkan jawaban.
- Kata sandi disimpan sebagai hash (werkzeug). Pesan gagal masuk sengaja tidak membedakan
  "email tidak ada" dan "sandi salah".
- Pembatas percobaan (in-memory per proses) menahan tebak-tebakan sandi dan pendaftaran massal.
"""
import hashlib
import hmac
import random
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

from psycopg.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from common.config import SECRET_KEY
from webapp.db import execute, q1, scalar, transaction
from webapp.services import profile

CAPTCHA_TTL = 300          # detik
GENERIC_LOGIN_ERROR = "Email atau kata sandi salah."
DISABLED_ERROR = "Akun ini dinonaktifkan. Silakan hubungi admin ShopFinder."


class AccountDisabled(Exception):
    """Kata sandi benar tetapi akun dinonaktifkan admin."""
_DUMMY_HASH = generate_password_hash("tidak-dipakai-hanya-penyeimbang-waktu")

# Halaman yang butuh akun -> nama fitur untuk pesan di halaman Masuk/Daftar.
PROTECTED_FEATURES = (
    ("/bandingkan", "Perbandingan harga"),
    ("/rekomendasi", "Rekomendasi"),
    ("/wishlist", "Wishlist"),
)


# ---------------------------------------------------------------------------
# Tujuan setelah masuk (?next=)
# ---------------------------------------------------------------------------
def safe_next(value, default="/"):
    """Hanya path internal (cegah open redirect seperti //evil.com atau https://evil.com)."""
    value = (value or "").strip()
    if not value.startswith("/") or value.startswith("//") or "\\" in value:
        return default
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return default
    return value


def feature_for(path):
    path = path or ""
    for prefix, label in PROTECTED_FEATURES:
        if path == prefix or path.startswith(prefix + "/") or path.startswith(prefix + "?"):
            return label
    return None


# ---------------------------------------------------------------------------
# Pembatas percobaan
# ---------------------------------------------------------------------------
_hits = {}
_hits_lock = threading.Lock()


def rate_limited(key, limit, window):
    """True bila `key` sudah mencapai `limit` percobaan dalam `window` detik (sekaligus mencatat percobaan ini)."""
    now = time.monotonic()
    with _hits_lock:
        recent = [t for t in _hits.get(key, ()) if now - t < window]
        if len(recent) >= limit:
            _hits[key] = recent
            return True
        recent.append(now)
        _hits[key] = recent
        if len(_hits) > 5000:          # jaga memori tetap kecil
            for k in [k for k, v in _hits.items() if not v or now - v[-1] >= window]:
                _hits.pop(k, None)
        return False


def clear_hits(key):
    with _hits_lock:
        _hits.pop(key, None)


# ---------------------------------------------------------------------------
# Captcha hitung
# ---------------------------------------------------------------------------
def _mac(nonce, answer):
    return hmac.new(SECRET_KEY.encode(), f"{nonce}|{answer}".encode(), hashlib.sha256).hexdigest()


def new_captcha(session):
    """Buat soal baru, simpan HMAC di session, kembalikan teks soal (mis. '8 + 1')."""
    a, b = random.randint(1, 9), random.randint(1, 9)
    nonce = secrets.token_hex(8)
    session["captcha"] = {"nonce": nonce, "mac": _mac(nonce, a + b), "exp": time.time() + CAPTCHA_TTL}
    return f"{a} + {b}"


def check_captcha(session, answer):
    """Cek jawaban; soal selalu dibuang (sekali pakai). Return (ok, pesan)."""
    cap = session.pop("captcha", None)
    if not cap or cap.get("exp", 0) < time.time():
        return False, "Soal verifikasi kedaluwarsa. Silakan jawab soal yang baru."
    try:
        value = int(str(answer).strip())
    except (TypeError, ValueError):
        return False, "Jawab soal verifikasi dengan angka."
    if not hmac.compare_digest(cap["mac"], _mac(cap["nonce"], value)):
        return False, "Jawaban verifikasi salah. Silakan coba soal yang baru."
    return True, ""


# ---------------------------------------------------------------------------
# Daftar
# ---------------------------------------------------------------------------
def _username_from_email(email):
    base = re.sub(r"[^a-z0-9._-]", "", email.split("@", 1)[0].lower())[:24] or "user"
    candidate = base
    while scalar("SELECT 1 FROM users WHERE lower(username) = %s", (candidate,)):
        candidate = f"{base}{secrets.randbelow(9000) + 1000}"
    return candidate


def validate_register(data):
    errors = {}
    name = " ".join(str(data.get("full_name", "")).split())
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password") or ""
    if not 2 <= len(name) <= 80:
        errors["full_name"] = "Nama lengkap 2–80 karakter."
    if not profile._EMAIL.match(email) or len(email) > 120:
        errors["email"] = "Format email tidak valid."
    if not isinstance(password, str) or not profile.MIN_PASSWORD <= len(password) <= profile.MAX_PASSWORD:
        errors["password"] = f"Kata sandi {profile.MIN_PASSWORD}–{profile.MAX_PASSWORD} karakter."
    return errors, name, email, password


def register(data, session):
    """Return (ok, errors{field: pesan}, user_id|None). Captcha diperiksa lebih dulu (sekali pakai)."""
    if str(data.get("website", "")).strip():          # honeypot: manusia tidak melihat kolom ini
        return False, {"form": "Pendaftaran ditolak."}, None
    ok, msg = check_captcha(session, data.get("captcha"))
    if not ok:
        return False, {"captcha": msg}, None
    errors, name, email, password = validate_register(data)
    if errors:
        return False, errors, None
    if scalar("SELECT 1 FROM users WHERE lower(email) = %s", (email,)):
        return False, {"email": "Email sudah terdaftar. Silakan masuk."}, None

    pw_hash = generate_password_hash(password)
    for _ in range(3):                                # ulangi bila username kebetulan bentrok
        username = _username_from_email(email)
        try:
            with transaction() as conn:
                row = conn.execute(
                    """INSERT INTO users (username, full_name, email, password_hash)
                       VALUES (%s, %s, %s, %s) RETURNING user_id""",
                    (username, name, email, pw_hash)).fetchone()
                conn.execute("INSERT INTO user_prefs (user_id) VALUES (%s) ON CONFLICT DO NOTHING",
                             (row["user_id"],))
            return True, {}, row["user_id"]
        except UniqueViolation as e:
            if "email" in str(e).lower():
                return False, {"email": "Email sudah terdaftar. Silakan masuk."}, None
    return False, {"form": "Gagal membuat akun. Silakan coba lagi."}, None


# ---------------------------------------------------------------------------
# Masuk
# ---------------------------------------------------------------------------
def authenticate(identifier, password):
    """identifier = email (atau username). Return user_id atau None; AccountDisabled bila akun dinonaktifkan."""
    identifier = (identifier or "").strip().lower()
    row = q1("SELECT user_id, password_hash, is_active FROM users WHERE lower(email) = %s OR lower(username) = %s",
             (identifier, identifier)) if identifier else None
    ok = check_password_hash(row["password_hash"] if row else _DUMMY_HASH, password or "")
    if not (row and ok):
        return None
    if not row["is_active"]:
        raise AccountDisabled()
    return row["user_id"]


def start_session(session, user_id):
    """Ganti isi session (cegah session fixation) lalu tandai user sebagai login."""
    session.clear()
    session["user_id"] = user_id
    session.permanent = True