"""Halaman Perbandingan: /bandingkan (alihkan ke produk dengan selisih harga terbesar)
dan /bandingkan/<product_id>."""
from flask import Blueprint, abort, redirect, render_template

from webapp.auth import current_user_id, login_required
from webapp.services import compare
from webapp.services.search import wishlisted_ids

bp = Blueprint("bandingkan", __name__)


@bp.get("/bandingkan")
@login_required
def index():
    pid = compare.top_deal_product_id()
    if pid is None:
        abort(404)
    return redirect(f"/bandingkan/{pid}", code=302)


@bp.get("/bandingkan/<int:product_id>")
@login_required
def detail(product_id):
    product = compare.get_product(product_id)
    if not product:
        abort(404)

    offers = compare.get_offers(product_id)
    summary = compare.summarize(offers)
    history = compare.get_history(product_id)
    timing = compare.get_timing(product_id)
    saved = product_id in wishlisted_ids(current_user_id(), [product_id])

    best = summary["best"]
    return render_template(
        "perbandingan.html",
        page="perbandingan",
        product=product,
        offers=offers,
        summary=summary,
        best=best,
        best_seller=compare.seller_label(best)[0] if best else None,
        best_kind=compare.seller_label(best)[1] if best else None,
        tiles=compare.spec_tiles(product, summary),
        history=history,
        history_stats=compare.history_stats(history),
        timing=timing,
        timing_main=compare.timing_headline(timing, best),
        similar=compare.similar_products(product),
        saved=saved,
        ter_note=compare.TER_NOTE,
    )