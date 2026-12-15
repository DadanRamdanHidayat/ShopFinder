"""Titik masuk ShopFinder (dipakai `python run_app.py` dan hasil build PyInstaller).

Urutan: baca .env -> cek koneksi Neon & data Gold -> pilih port bebas -> buka browser -> jalankan Flask.
Semua data produk & harga adalah SIMULASI.
"""
import os
import socket
import sys
import threading
import webbrowser

if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from common.config import ENV_FILE, ConfigError, require_database_url  # noqa: E402


def pause_if_frozen():
    """Di .exe (jendela konsol) tahan jendela supaya pesan error sempat dibaca."""
    if getattr(sys, "frozen", False):
        try:
            input("\nTekan Enter untuk menutup...")
        except EOFError:
            pass


def fail(message, code=1):
    print(f"\n[ERROR] {message}", file=sys.stderr)
    pause_if_frozen()
    sys.exit(code)


def free_port(start=5000):
    for port in range(start, start + 50):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def preflight():
    """Pastikan database bisa dihubungi dan data Gold sudah dimuat. Mengembalikan daftar peringatan."""
    import psycopg

    try:
        url = require_database_url()
    except ConfigError as e:
        fail(str(e))
    warnings = []
    try:
        with psycopg.connect(url, prepare_threshold=None, connect_timeout=15) as conn:
            tables = {r[0] for r in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()")}
            if "gold_products" not in tables:
                fail("Tabel Gold belum ada di database. Jalankan dulu:  python -m db.load_gold")
            n = conn.execute("SELECT count(*) FROM gold_products").fetchone()[0]
            if n == 0:
                fail("Tabel gold_products kosong. Jalankan dulu:  python -m db.load_gold")
            if "users" not in tables:
                fail("Tabel users belum ada di database. Jalankan dulu:  python -m db.load_gold")
            has_role = conn.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() "
                                    "AND table_name = 'users' AND column_name = 'role'").fetchone()
            if not has_role or "v_products" not in {r[0] for r in conn.execute(
                    "SELECT table_name FROM information_schema.views WHERE table_schema = current_schema()")}:
                fail("Skema dashboard admin belum dipasang di database. Jalankan dulu:\n"
                     "  python -m db.admin_setup --email EMAIL_ADMIN")
    except psycopg.OperationalError as e:
        fail(f"Tidak bisa terhubung ke database Neon.\n{e}\nPeriksa koneksi internet dan DATABASE_URL di {ENV_FILE}", 2)
    return warnings


def main():
    warnings = preflight()
    from webapp.app import app

    port = int(os.getenv("PORT") or 0) or free_port()
    url = f"http://127.0.0.1:{port}"
    print("=" * 60)
    print(" ShopFinder - perbandingan harga belanja online")
    print(" DATA SIMULASI (bukan data resmi Shopee/Tokopedia/TikTok Shop/Lazada)")
    print("=" * 60)
    for w in warnings:
        print(f"[PERINGATAN] {w}")
    print(f"Berjalan di {url}  (tekan Ctrl+C atau tutup jendela ini untuk berhenti)")
    if os.getenv("NO_BROWSER") != "1":
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass