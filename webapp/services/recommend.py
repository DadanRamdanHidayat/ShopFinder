"""Mesin rekomendasi (halaman /rekomendasi).

Per produk dipilih SATU penawaran terbaik: yang TER-nya paling kecil di antara penawaran
yang lolos filter (stok ada, rating, budget, marketplace). TER sudah memasukkan total bayar,
trust toko, dan penalti diskon palsu. Lalu tiap produk diberi skor 0-100:

    harga    = keunggulan TER dibanding penawaran termahal produk itu (+ diskon asli)
    rating   = rating penawaran
    trust    = skor kepercayaan toko (gold_stores.trust), bonus untuk Official Store
    populer  = total terjual semua marketplace (skala log)

Bobot tiap faktor bergantung pada "Prioritas Produk" yang dipilih di UI.
"""
import math

from webapp.db import q, q1
from webapp.services.categories import (UI_CATEGORIES, db_categories_for, store_code, store_label,
                                        ui_category_of)

PRIORITIES = ["Value for Money", "Harga Termurah", "Kualitas Terbaik", "Rating Tertinggi"]
DEFAULT_PRIORITY = "Value for Money"
RATING_OPTIONS = (4.8, 4.5, 4.0)
DEFAULT_BUDGET = 10_000_000
MAX_BUDGET = 1_000_000_000

WEIGHTS = {                 # harga, rating, trust, populer
    "Value for Money": (0.35, 0.25, 0.25, 0.15),
    "Harga Termurah": (0.65, 0.10, 0.15, 0.10),
    "Kualitas Terbaik": (0.15, 0.35, 0.35, 0.15),
    "Rating Tertinggi": (0.10, 0.60, 0.20, 0.10),
}
FAKE_PENALTY = 10           # poin skor

PRIORITY_NOTE = {
    "Value for Money": "perpaduan harga, rating, dan kepercayaan toko",
    "Harga Termurah": "total bayar paling hemat",
    "Kualitas Terbaik": "rating dan kepercayaan toko tertinggi",
    "Rating Tertinggi": "rating pembeli tertinggi",
}


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------
class RecInput:
    """Preferensi yang sudah divalidasi."""

    def __init__(self, category="all", budget=DEFAULT_BUDGET, rating=4.5, marketplace="all",
                 priority=DEFAULT_PRIORITY):
        self.category = category if category in UI_CATEGORIES else "all"
        self.budget = min(max(int(budget or DEFAULT_BUDGET), 1), MAX_BUDGET)
        self.rating = min(RATING_OPTIONS, key=lambda r: abs(r - float(rating or 4.5)))
        self.store = store_code(marketplace) if marketplace and marketplace != "all" else None
        self.priority = priority if priority in PRIORITIES else DEFAULT_PRIORITY

    @property
    def marketplace_value(self):
        """Nilai untuk <option> marketplace di UI ('all' | Tokopedia | Shopee | Lazada | TikTok Shop)."""
        return store_label(self.store) if self.store else "all"


def _money(value, default=None):
    """'10.000.000' / '10000000' -> 10000000.0 (titik/koma = pemisah ribuan)."""
    try:
        v = float(str(value).replace(".", "").replace(",", "").strip())
        return v if v > 0 else default
    except (TypeError, ValueError):
        return default


def _rating(value, default=4.5):
    try:
        return float(str(value).replace(",", ".").strip())
    except (TypeError, ValueError):
        return default


def parse_input(args, defaults=None):
    """Baca dari request.args; nilai yang tidak dikirim memakai preferensi tersimpan user."""
    d = defaults or {}
    has_any = any(k in args for k in ("category", "budget", "rating", "marketplace", "priority"))
    src = args if has_any else {}
    return RecInput(
        category=src.get("category") or d.get("category", "all"),
        budget=_money(src.get("budget"), d.get("budget", DEFAULT_BUDGET)),
        rating=_rating(src.get("rating"), d.get("rating", 4.5)),
        marketplace=src.get("marketplace") or d.get("marketplace", "all"),
        priority=src.get("priority") or DEFAULT_PRIORITY,
    ), has_any


def default_prefs(user_id):
    """Preferensi tersimpan (user_prefs) -> nilai awal form. Kosong bila belum ada."""
    if not user_id:
        return {}
    row = q1("SELECT fav_categories, fav_marketplaces, default_budget, min_rating FROM user_prefs WHERE user_id = %s",
             (user_id,))
    if not row:
        return {}
    cats = [c for c in (row["fav_categories"] or []) if c in UI_CATEGORIES]
    stores = row["fav_marketplaces"] or []
    return {
        "category": cats[0] if len(cats) == 1 else "all",
        "budget": row["default_budget"] or DEFAULT_BUDGET,
        "rating": row["min_rating"] or 4.5,
        "marketplace": stores[0] if len(stores) == 1 else "all",
    }


# ---------------------------------------------------------------------------
# Kandidat & skor
# ---------------------------------------------------------------------------
def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def _candidates(inp: RecInput):
    where, args = ["o.stock > 0", "o.rating >= %s", "o.total <= %s"], [inp.rating, inp.budget]
    if inp.store:
        where.append("o.store = %s")
        args.append(inp.store)
    if inp.category != "all":
        where.append("p.category = ANY(%s)")
        args.append(db_categories_for([inp.category]))
    return q(f"""
        WITH pa AS (
            SELECT product_id, max(ter) AS max_ter, max(total) AS max_total_all, sum(sold) AS sold_all
            FROM gold_offers WHERE stock > 0 GROUP BY product_id
        )
        SELECT DISTINCT ON (o.product_id)
               p.product_id, p.title, p.brand, p.category, p.image, p.size_label, p.n_offers,
               o.store, o.price, o.total, o.ter, o.true_disc, o.fake, o.rating, o.reviews, o.sold,
               o.stock, o.seller, o.seller_type, s.trust, pa.max_ter, pa.max_total_all, pa.sold_all
        FROM gold_offers o
        JOIN v_products p ON p.product_id = o.product_id
        JOIN gold_stores s ON s.store = o.store
        JOIN pa ON pa.product_id = o.product_id
        WHERE {' AND '.join(where)}
        ORDER BY o.product_id, o.ter ASC, o.total ASC
    """, args)


def _rp(v):
    return "Rp " + f"{int(round(v)):,}".replace(",", ".")


def _reason(c):
    """Satu kalimat alasan berdasarkan fakta penawaran terpilih."""
    parts = []
    if c["spread_pct"] >= 3 and c["saving"] > 0:
        parts.append(f"hemat {_rp(c['saving'])} ({c['spread_pct']}%) dibanding penawaran termahal")
    if c["discount_pct"] >= 5 and not c["fake"]:
        parts.append(f"diskon asli {c['discount_pct']}% dari median harga 7 hari")
    if c["seller_type"] == "official":
        parts.append("dijual di Official Store")
    if c["rating"] >= 4.5:
        parts.append(f"rating {c['rating']:.1f}")
    if c["trust"] >= 80:
        parts.append(f"toko terpercaya (trust {c['trust']:.0f}/100)")
    if not parts:
        parts.append(f"total bayar {_rp(c['total'])} sudah termasuk ongkir, biaya layanan, dan voucher")
    text = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " dan " + parts[-1]
    text = text[0].upper() + text[1:] + f" di {c['store_label']}."
    if c["fake"]:
        text += " Waspada: diskon yang diklaim toko ini diduga palsu."
    return text


def _prepare(rows):
    """Hitung komponen skor 0-1 untuk tiap kandidat."""
    max_pop = max((math.log1p(r["sold_all"] or 0) for r in rows), default=1) or 1
    out = []
    for r in rows:
        max_ter = r["max_ter"] or r["ter"] or 1
        spread = _clamp((max_ter - r["ter"]) / max_ter)
        spread_total = _clamp(((r["max_total_all"] or r["total"]) - r["total"]) / (r["max_total_all"] or 1))
        disc = r["true_disc"] or 0
        trust = _clamp((r["trust"] or 0) / 100)
        official = 1.0 if r["seller_type"] == "official" else (0.5 if r["seller_type"] == "power" else 0.0)
        c = {
            "product_id": r["product_id"], "title": r["title"], "size_label": r["size_label"],
            "full_title": f'{r["title"]} {r["size_label"]}'.strip() if r["size_label"] else r["title"],
            "brand": r["brand"], "category": r["category"], "ui_category": ui_category_of(r["category"]),
            "image": r["image"], "store": r["store"], "store_label": store_label(r["store"]),
            "seller": r["seller"], "seller_type": r["seller_type"], "price": r["price"], "total": r["total"],
            "ter": r["ter"], "rating": r["rating"] or 0, "reviews": r["reviews"] or 0, "trust": r["trust"] or 0,
            "fake": bool(r["fake"]), "discount_pct": int(round(disc * 100)),
            "saving": round((r["max_total_all"] or r["total"]) - r["total"]),
            "spread_pct": int(round(spread_total * 100)),
            "sold_all": r["sold_all"] or 0,
            # komponen 0-1
            "f_price": _clamp(0.7 * _clamp(spread / 0.25) + 0.3 * _clamp(disc / 0.25)),
            "f_rating": _clamp(((r["rating"] or 0) - 3.5) / 1.5),
            "f_trust": _clamp(0.85 * trust + 0.15 * official),
            "f_pop": math.log1p(r["sold_all"] or 0) / max_pop,
        }
        out.append(c)
    return out


def _score(c, priority):
    w = WEIGHTS[priority]
    s = 100 * (w[0] * c["f_price"] + w[1] * c["f_rating"] + w[2] * c["f_trust"] + w[3] * c["f_pop"])
    if c["fake"]:
        s -= FAKE_PENALTY
    return int(round(_clamp(s, 0, 100)))


def recommend(inp: RecInput, top_n=5):
    """Kembalikan {items, hemat, kualitas, value, n_candidates, input}.

    items    : top_n produk untuk prioritas terpilih (urut skor)
    hemat    : 2 produk dengan keunggulan harga terbesar
    kualitas : 2 produk dengan skor kualitas (rating + trust) tertinggi
    value    : 2 produk dengan skor Value for Money tertinggi
    """
    cands = _prepare(_candidates(inp))
    for c in cands:
        c["score"] = _score(c, inp.priority)
        c["score_value"] = _score(c, "Value for Money")
        c["score_quality"] = _score(c, "Kualitas Terbaik")
        c["reason"] = _reason(c)

    def top(key, n, reverse=True):
        return sorted(cands, key=lambda c: (key(c), c["reviews"], -c["product_id"]), reverse=reverse)[:n]

    items = top(lambda c: c["score"], top_n)
    for i, c in enumerate(items, 1):
        c["rank"] = i
    hemat = top(lambda c: (c["f_price"], -c["total"]), 2)
    for c in hemat:
        c["badge"] = f'-{c["discount_pct"]}%' if c["discount_pct"] >= 1 else f'Hemat {c["spread_pct"]}%'
    return {
        "items": items,
        "hemat": hemat,
        "kualitas": top(lambda c: c["score_quality"], 2),
        "value": top(lambda c: c["score_value"], 2),
        "n_candidates": len(cands),
        "input": inp,
        "note": PRIORITY_NOTE[inp.priority],
    }