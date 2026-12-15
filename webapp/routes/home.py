"""Halaman Home (/)."""
from datetime import datetime, timedelta, timezone

from flask import Blueprint, render_template

from webapp.auth import current_user_id
from webapp.db import gold_meta
from webapp.services import search
from webapp.services.categories import HOME_TILES

bp = Blueprint("home", __name__)

WIB = timezone(timedelta(hours=7))


def countdown_target(meta):
    """gold_meta.next_twin_date ('12.12.2026') -> ISO 8601 tengah malam WIB, atau None."""
    raw = (meta or {}).get("next_twin_date")
    if not raw:
        return None, None
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(raw.strip(), fmt).replace(tzinfo=WIB)
            return dt.isoformat(), raw.strip()
        except ValueError:
            continue
    return None, raw


@bp.get("/")
def index():
    meta = gold_meta()
    deal = search.best_deal_today()
    exclude = [deal["product_id"]] if deal else []
    recs = search.top_deals(limit=4, exclude=exclude)
    exclude += [c["product_id"] for c in recs]
    trend = search.trending(limit=4, exclude=exclude)

    counts = search.category_counts()
    tiles = [dict(t, count=counts.get(t.get("kategori"), 0)) for t in HOME_TILES]

    ids = [c["product_id"] for c in recs + trend] + exclude[:1]
    saved = search.wishlisted_ids(current_user_id(), ids)
    target_iso, twin_label = countdown_target(meta)

    return render_template(
        "home.html",
        page="home",
        tiles=tiles,
        recs=recs,
        deal=deal,
        trend=trend,
        saved=saved,
        countdown_iso=target_iso,
        twin_label=twin_label,
        popular=["Laptop", "HP", "Earphone", "Smartwatch", "Sepatu"],
    )
