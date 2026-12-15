"""Halaman Cari Produk (/cari) + endpoint hasil parsial untuk cari.js.

Parameter (GET, sama untuk keduanya):
    q, kategori (boleh berulang), marketplace (boleh berulang), min, max,
    rating (0 | 4.5 | 4.8), diskon20=1, stok=0|1 (default 1), official=1,
    sort (relevan|termurah|termahal|rating|diskon), page
"""
from flask import Blueprint, get_template_attribute, jsonify, render_template, request

from webapp.auth import current_user_id
from webapp.services import search
from webapp.services.categories import STORE_LABELS, UI_CATEGORIES

bp = Blueprint("cari", __name__)

HISTORY_CHIPS = [  # chip riwayat pencarian (label tampilan, kata kunci yang dicari)
    ("Laptop OLED", "Laptop"),
    ("Sony WH-1000XM5", "Sony"),
    ("Smartwatch AMOLED", "Smartwatch"),
    ("Air Fryer Philips", "Philips"),
]


def _run():
    f = search.SearchFilters.from_args(request.args)
    result = search.search_products(f)
    saved = search.wishlisted_ids(current_user_id(), [c["product_id"] for c in result["items"]])
    window = search.page_window(result["page"], result["pages"])
    return f, result, saved, window


@bp.get("/cari")
def index():
    f, result, saved, window = _run()
    return render_template(
        "cariproduk.html",
        page="cari",
        f=f,
        result=result,
        saved=saved,
        window=window,
        sorts=search.SORTS,
        ui_categories=UI_CATEGORIES,
        store_labels=STORE_LABELS,
        history_chips=HISTORY_CHIPS,
    )


@bp.get("/cari/hasil")
def hasil():
    """Dipanggil cari.js tiap filter berubah: kembalikan potongan HTML grid & pagination."""
    f, result, saved, window = _run()
    grid = get_template_attribute("components/product_card.html", "result_grid")
    pager = get_template_attribute("components/pagination.html", "pagination")
    return jsonify(
        ok=True,
        count=len(result["items"]),
        total=result["total"],
        page=result["page"],
        pages=result["pages"],
        grid_html=str(grid(result, saved, f)),
        pagination_html=str(pager(result, window)),
    )
