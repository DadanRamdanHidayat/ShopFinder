"""Halaman Rekomendasi (/rekomendasi) + hasil parsial untuk rekomendasi.js.

Parameter: category (all|Elektronik|Handphone|Aksesoris|Rumah|Olahraga), budget, rating (4.0|4.5|4.8),
marketplace (all|Shopee|Tokopedia|Lazada|TikTok Shop), priority (Value for Money|Harga Termurah|
Kualitas Terbaik|Rating Tertinggi). Tanpa parameter -> memakai preferensi tersimpan user. Wajib login.
"""
from flask import Blueprint, get_template_attribute, jsonify, render_template, request

from webapp.auth import current_user_id, login_required
from webapp.services import recommend
from webapp.services.categories import UI_CATEGORIES

bp = Blueprint("rekomendasi", __name__)


def _run():
    defaults = recommend.default_prefs(current_user_id())
    inp, has_args = recommend.parse_input(request.args, defaults)
    return inp, recommend.recommend(inp), has_args


@bp.get("/rekomendasi")
@login_required
def index():
    inp, res, has_args = _run()
    return render_template(
        "rekomendasi.html",
        page="rekomendasi",
        inp=inp,
        res=res,
        priorities=recommend.PRIORITIES,
        ui_categories=UI_CATEGORIES,
        from_prefs=not has_args,
    )


@bp.get("/rekomendasi/hasil")
@login_required
def hasil():
    inp, res, _ = _run()
    render = get_template_attribute("components/rekomendasi_results.html", "rec_results")
    return jsonify(ok=True, count=len(res["items"]), candidates=res["n_candidates"], html=str(render(res)))