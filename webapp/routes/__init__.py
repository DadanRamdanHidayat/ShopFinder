"""Registrasi semua blueprint halaman & API.

Tiap modul di ROUTE_MODULES wajib punya objek Blueprint bernama `bp`.
Modul yang belum ada di-skip dengan peringatan, sehingga aplikasi tetap
bisa dijalankan selama pengerjaan bertahap.
"""
import importlib
import logging

log = logging.getLogger(__name__)

# Modul route; urutan = urutan registrasi.
ROUTE_MODULES = [
    "webapp.routes.media",        # /media/produk/<file>, /media/marketplace/<file>
    "webapp.routes.home",         # /
    "webapp.routes.cari",         # /cari
    "webapp.routes.bandingkan",   # /bandingkan, /bandingkan/<id>
    "webapp.routes.rekomendasi",  # /rekomendasi
    "webapp.routes.wishlist",     # /wishlist, /api/wishlist/<id>
    "webapp.routes.profil",       # /profil
    "webapp.routes.admin",        # /admin/..., /api/admin/...
]

# Menu navbar (urutan sama dengan UI asli). href berupa path tetap supaya
# navbar tetap tampil walau sebuah blueprint belum terdaftar.
NAV_ITEMS = [
    {"key": "home", "label": "Home", "href": "/"},
    {"key": "cari", "label": "Cari Produk", "href": "/cari"},
    {"key": "rekomendasi", "label": "Rekomendasi", "href": "/rekomendasi"},
    {"key": "perbandingan", "label": "Perbandingan", "href": "/bandingkan"},
    {"key": "wishlist", "label": "Wishlist", "href": "/wishlist"},
]

PATHS = {item["key"]: item["href"] for item in NAV_ITEMS}
PATHS["profil"] = "/profil"


def path_for(key):
    """Path halaman berdasarkan kuncinya (dipakai template: url_for_path('cari'))."""
    return PATHS.get(key, "/")


def register_routes(app):
    loaded = []
    for name in ROUTE_MODULES:
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as e:
            if e.name == name:          # modulnya sendiri belum dibuat -> lewati
                log.warning("Route %s belum ada, dilewati.", name)
                continue
            raise                       # import di dalam modul gagal -> error asli
        app.register_blueprint(module.bp)
        loaded.append(name.rsplit(".", 1)[-1])
    app.config["SF_ROUTES"] = loaded
    return loaded