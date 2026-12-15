"""Halaman Wishlist (/wishlist) dan API:

    GET    /api/wishlist            -> { ok, count, ids: [...] }
    POST   /api/wishlist/<id>       -> body {"action": "toggle"|"add"|"remove"} (default toggle)
    DELETE /api/wishlist/<id>       -> hapus
    Respons: { ok, product_id, saved, count, notif_count }
"""
from flask import Blueprint, jsonify, render_template, request

from webapp.auth import current_user_id, login_required
from webapp.services import wishlist as svc

bp = Blueprint("wishlist", __name__)


def _state(product_id, saved):
    uid = current_user_id()
    return jsonify(ok=True, product_id=product_id, saved=saved,
                   count=svc.count(uid), notif_count=svc.price_drop_count(uid))


@bp.get("/wishlist")
@login_required
def index():
    items = svc.list_items(current_user_id())
    return render_template("wishlist.html", page="wishlist", items=items, count=len(items))


@bp.get("/api/wishlist")
@login_required
def api_list():
    uid = current_user_id()
    items = svc.list_items(uid)
    return jsonify(ok=True, count=len(items), ids=[i["product_id"] for i in items])


@bp.route("/api/wishlist/<int:product_id>", methods=["POST", "DELETE"])
@login_required
def api_toggle(product_id):
    uid = current_user_id()
    if request.method == "DELETE":
        action = "remove"
    else:
        body = request.get_json(silent=True) or {}
        action = body.get("action", "toggle")
    if action not in ("toggle", "add", "remove"):
        return jsonify(ok=False, error="Aksi tidak dikenal."), 400
    try:
        if action == "toggle":
            saved = svc.toggle(uid, product_id)
        elif action == "add":
            svc.add(uid, product_id)
            saved = True
        else:
            svc.remove(uid, product_id)
            saved = False
    except svc.ProductNotFound as e:
        return jsonify(ok=False, error=str(e)), 404
    return _state(product_id, saved)