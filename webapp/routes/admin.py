"""Dashboard admin (/admin). Semua endpoint wajib login sebagai admin.

Halaman:
    /admin            ringkasan (jumlah tamu, user, produk, grafik pendaftaran, wishlist teratas)
    /admin/user       kelola user (cari, nonaktifkan, hapus, reset sandi)
    /admin/pipeline   status data Gold + jalankan ulang pipeline
    /admin/toko       ubah trust, ongkir, biaya layanan, voucher per marketplace
    /admin/produk     sembunyikan / tampilkan produk
API (JSON): /api/admin/...
"""
from flask import Blueprint, jsonify, render_template, request

from webapp.auth import admin_required, current_user_id
from webapp.services import dashboard as svc
from webapp.services import pipeline_runner
from webapp.services.categories import STORE_LABELS

bp = Blueprint("admin", __name__)


def _page():
    try:
        return max(int(request.args.get("page", 1)), 1)
    except ValueError:
        return 1


def _guard(fn, *args):
    """Jalankan aksi admin; AdminError -> JSON 422 berisi pesan."""
    try:
        return jsonify(ok=True, **(fn(*args) or {}))
    except svc.AdminError as e:
        return jsonify(ok=False, error=str(e)), 422


# ----------------------------- halaman -----------------------------
@bp.get("/admin")
@admin_required
def index():
    return render_template("admin/ringkasan.html", section="ringkasan", ov=svc.overview())


@bp.get("/admin/user")
@admin_required
def users():
    search = request.args.get("q", "").strip()[:60]
    rows, pg = svc.list_users(search, _page())
    return render_template("admin/user.html", section="user", rows=rows, pg=pg, search=search)


@bp.get("/admin/pipeline")
@admin_required
def pipeline_page():
    return render_template("admin/pipeline.html", section="pipeline", st=svc.data_stats(),
                           run=pipeline_runner.snapshot())


@bp.get("/admin/toko")
@admin_required
def stores():
    return render_template("admin/toko.html", section="toko", stores=svc.list_stores(),
                           fields=svc.STORE_FORM, store_labels=STORE_LABELS)


@bp.get("/admin/produk")
@admin_required
def products():
    search = request.args.get("q", "").strip()[:60]
    only_hidden = request.args.get("tersembunyi") == "1"
    rows, pg = svc.list_products(search, only_hidden, _page())
    return render_template("admin/produk.html", section="produk", rows=rows, pg=pg, search=search,
                           only_hidden=only_hidden)


# ----------------------------- API user -----------------------------
@bp.post("/api/admin/user/<int:user_id>/aktif")
@admin_required
def api_user_active(user_id):
    if user_id == current_user_id():
        return jsonify(ok=False, error="Tidak bisa mengubah akun sendiri."), 422
    active = bool((request.get_json(silent=True) or {}).get("active"))
    return _guard(lambda: svc.set_user_active(user_id, active))


@bp.delete("/api/admin/user/<int:user_id>")
@admin_required
def api_user_delete(user_id):
    if user_id == current_user_id():
        return jsonify(ok=False, error="Tidak bisa menghapus akun sendiri."), 422
    return _guard(lambda: svc.delete_user(user_id))


@bp.post("/api/admin/user/<int:user_id>/reset-sandi")
@admin_required
def api_user_reset(user_id):
    return _guard(lambda: {"password": svc.reset_user_password(user_id)})


# ----------------------------- API pipeline -----------------------------
@bp.post("/api/admin/pipeline/jalankan")
@admin_required
def api_pipeline_run():
    if not pipeline_runner.available():
        return jsonify(ok=False, error="Pipeline tidak tersedia di versi portable."), 422
    if not pipeline_runner.start():
        return jsonify(ok=False, error="Pipeline sedang berjalan."), 409
    return jsonify(ok=True, **pipeline_runner.snapshot())


@bp.get("/api/admin/pipeline/status")
@admin_required
def api_pipeline_status():
    return jsonify(ok=True, **pipeline_runner.snapshot())


# ----------------------------- API toko -----------------------------
@bp.post("/api/admin/toko/<store>")
@admin_required
def api_store_save(store):
    return _guard(lambda: {"offers": svc.save_store(store, request.get_json(silent=True) or {})})


@bp.post("/api/admin/toko/<store>/reset")
@admin_required
def api_store_reset(store):
    return _guard(lambda: svc.reset_store(store))


# ----------------------------- API produk -----------------------------
@bp.post("/api/admin/produk/<int:product_id>/sembunyi")
@admin_required
def api_product_hide(product_id):
    body = request.get_json(silent=True) or {}
    return _guard(lambda: svc.set_product_hidden(product_id, bool(body.get("hidden")), body.get("reason")))