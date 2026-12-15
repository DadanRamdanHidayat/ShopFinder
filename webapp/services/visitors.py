"""Penghitung tamu (pengunjung yang belum login).

Setiap browser tamu diberi cookie `sf_guest` berisi ID acak. ID itu dicatat SEKALI (tabel guest_visitors)
saat tamu pertama kali membuka halaman. Tidak menyimpan IP, user agent, atau halaman yang dibuka:
yang tampil di dashboard hanya jumlahnya. Satu angka = satu browser/perangkat, bukan satu orang.
"""
import re
import secrets

from webapp.db import execute, q1
from webapp.services.accounts import rate_limited

COOKIE = "sf_guest"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365
NEW_GUESTS_PER_IP = (30, 3600)          # batasi lonjakan palsu dari satu alamat
_BOT = re.compile(r"bot|crawl|spider|slurp|curl|wget|python-requests|httpx|headless|monitor|uptime|preview",
                  re.I)
_SKIP_PREFIXES = ("/admin", "/api/", "/static/", "/media/", "/healthz", "/favicon")


def wants_count(request, response):
    """True bila request ini layak mencatat tamu baru."""
    if request.method != "GET" or response.status_code != 200 or response.mimetype != "text/html":
        return False
    if request.path.startswith(_SKIP_PREFIXES) or request.path.endswith("/hasil"):
        return False
    if request.cookies.get(COOKIE):
        return False
    ua = request.headers.get("User-Agent", "")
    return bool(ua) and not _BOT.search(ua)


def record_new_guest(ip):
    """Catat tamu baru. Return guest_id untuk dipasang di cookie, atau None bila dibatasi."""
    if rate_limited(("tamu", ip), *NEW_GUESTS_PER_IP):
        return None
    guest_id = secrets.token_hex(16)
    execute("INSERT INTO guest_visitors (guest_id) VALUES (%s) ON CONFLICT DO NOTHING", (guest_id,))
    return guest_id


def counts():
    """{'total': int, 'today': int} (hari ini menurut WIB)."""
    row = q1("""
        SELECT count(*) AS total,
               count(*) FILTER (WHERE (first_seen AT TIME ZONE 'Asia/Jakarta')::date
                                    = (now() AT TIME ZONE 'Asia/Jakarta')::date) AS today
        FROM guest_visitors""")
    return {"total": int(row["total"]), "today": int(row["today"])}