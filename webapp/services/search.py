"""Pencarian produk (/cari) dan data Home dari tabel Gold di Neon.

Satu kartu = satu produk (gold_products). Harga yang ditampilkan adalah
TOTAL BAYAR termurah (harga + ongkir + biaya layanan - voucher) dari penawaran
yang lolos filter. Diskon yang dipakai adalah DISKON ASLI (true_disc, dihitung
dari median riwayat harga), bukan klaim coret dari toko, sehingga diskon palsu
tidak ikut terhitung.
"""
import math
from dataclasses import dataclass, field

from common.config import PAGE_SIZE
from webapp.db import q
from webapp.services.categories import (UI_CATEGORIES, categories_for_word, db_categories_for,
                                        store_codes, store_label, ui_category_of)

SORTS = {
    "relevan": "Paling Relevan",
    "termurah": "Harga Termurah",
    "termahal": "Harga Termahal",
    "rating": "Rating Tertinggi",
    "diskon": "Diskon Terbesar",
}
RATING_CHOICES = (4.8, 4.5, 0.0)
MAX_QUERY_WORDS = 6


# ---------------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------------
def _num(value):
    try:
        v = float(str(value).replace(".", "").replace(",", "").strip())
        return v if v > 0 and math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _flag(value, default=False):
    if value is None:
        return default
    return str(value).lower() in ("1", "true", "on", "yes", "ya")


@dataclass
class SearchFilters:
    q: str = ""
    kategori: list = field(default_factory=list)      # key UI: Elektronik, Handphone, ...
    marketplace: list = field(default_factory=list)   # kode toko: shopee, tokopedia, lazada, tiktok
    price_min: float = None
    price_max: float = None
    rating: float = 0.0
    diskon20: bool = False
    stok: bool = True
    official: bool = False
    sort: str = "relevan"
    page: int = 1

    @classmethod
    def from_args(cls, args):
        """Baca dari request.args (nama parameter sama dengan yang dikirim cari.js)."""
        kategori = [k for k in args.getlist("kategori") if k in UI_CATEGORIES]
        rating = _num(args.get("rating")) or 0.0
        rating = rating if rating in RATING_CHOICES else 0.0
        sort = args.get("sort", "relevan")
        try:
            page = max(int(args.get("page", 1)), 1)
        except (TypeError, ValueError):
            page = 1
        pmin, pmax = _num(args.get("min")), _num(args.get("max"))
        if pmin and pmax and pmin > pmax:
            pmin, pmax = pmax, pmin
        return cls(
            q=(args.get("q") or "").strip()[:100],
            kategori=kategori,
            marketplace=store_codes(args.getlist("marketplace")),
            price_min=pmin,
            price_max=pmax,
            rating=rating,
            diskon20=_flag(args.get("diskon20")),
            stok=_flag(args.get("stok"), default=True),
            official=_flag(args.get("official")),
            sort=sort if sort in SORTS else "relevan",
            page=page,
        )

    def is_default(self):
        return not (self.q or self.kategori or self.marketplace or self.price_min or self.price_max
                    or self.rating or self.diskon20 or self.official or not self.stok)


# ---------------------------------------------------------------------------
# Bentuk data kartu
# ---------------------------------------------------------------------------
def normal_total(row):
    """Total bayar jika dibeli pada harga normal (median riwayat). None bila tidak sedang turun harga."""
    disc = row.get("true_disc") or 0
    price = row.get("price") or 0
    if disc < 0.01 or disc >= 1 or not price:
        return None
    median_price = price / (1 - disc)
    return round(row["total"] + (median_price - price))


def to_card(row):
    """Baris SQL -> dict siap dipakai components/product_card.html."""
    disc = row.get("true_disc") or 0
    return {
        "product_id": row["product_id"],
        "title": row["title"],
        "full_title": f'{row["title"]} {row["size_label"]}'.strip() if row.get("size_label") else row["title"],
        "brand": row.get("brand"),
        "size_label": row.get("size_label"),
        "category": row.get("category"),
        "ui_category": ui_category_of(row.get("category")),
        "image": row.get("image"),
        "store": row.get("store"),
        "store_label": store_label(row.get("store")),
        "seller": row.get("seller"),
        "seller_type": row.get("seller_type"),
        "price": row.get("price"),
        "total": row.get("total"),
        "normal_total": normal_total(row),
        "discount_pct": int(round(disc * 100)),
        "fake": bool(row.get("fake")),
        "rating": row.get("rating") or 0,
        "reviews": row.get("reviews") or 0,
        "sold": row.get("sold") or 0,
        "stock": row.get("stock") or 0,
        "n_offers": row.get("n_offers") or 0,
        "min_total": row.get("min_total"),
        "max_total": row.get("max_total"),
    }


# ---------------------------------------------------------------------------
# Pencarian
# ---------------------------------------------------------------------------
_BEST_OFFER_COLS = ("o.product_id, o.store, o.price, o.total, o.true_disc, o.fake, o.rating, o.reviews, "
                    "o.sold, o.stock, o.seller, o.seller_type")


def _query_words(text):
    words = [w for w in "".join(c if c.isalnum() or c in " -/" else " " for c in text.lower()).split() if w]
    return words[:MAX_QUERY_WORDS]


def search_products(f: SearchFilters, page_size=PAGE_SIZE):
    """Kembalikan dict: items, total, page, pages, page_size."""
    offer_where, offer_args = [], []
    if f.stok:
        offer_where.append("o.stock > 0")
    if f.marketplace:
        offer_where.append("o.store = ANY(%s)")
        offer_args.append(f.marketplace)
    if f.official:
        offer_where.append("o.seller_type = 'official'")
    if f.rating:
        offer_where.append("o.rating >= %s")
        offer_args.append(f.rating)

    prod_where, prod_args = [], []
    db_cats = db_categories_for(f.kategori)
    if f.kategori:
        prod_where.append("p.category = ANY(%s)")
        prod_args.append(db_cats)
    words = _query_words(f.q)
    for w in words:
        like = f"%{w}%"
        cats = categories_for_word(w)
        cond = ("(lower(p.title) LIKE %s OR lower(p.brand) LIKE %s OR lower(p.category) LIKE %s "
                "OR lower(coalesce(p.size_label, '')) LIKE %s")
        args = [like, like, like, like]
        if cats:
            cond += " OR p.category = ANY(%s)"
            args.append(cats)
        prod_where.append(cond + ")")
        prod_args.extend(args)
    if f.price_min:
        prod_where.append("b.total >= %s")
        prod_args.append(f.price_min)
    if f.price_max:
        prod_where.append("b.total <= %s")
        prod_args.append(f.price_max)
    if f.diskon20:
        prod_where.append("b.true_disc >= 0.20")

    relevance = None
    rel_args = []
    if f.q:
        relevance = ("(CASE WHEN lower(p.title) LIKE %s THEN 2 WHEN lower(p.title) LIKE %s THEN 1 ELSE 0 END"
                     " + similarity(lower(p.title), %s))")
        ql = f.q.lower()
        rel_args = [f"{ql}%", f"%{ql}%", ql]

    order = {
        "relevan": (f"{relevance} DESC, " if relevance else "") + "b.sold DESC, p.product_id",
        "termurah": "b.total ASC, p.product_id",
        "termahal": "b.total DESC, p.product_id",
        "rating": "b.rating DESC, b.reviews DESC, p.product_id",
        "diskon": "b.true_disc DESC, b.total ASC, p.product_id",
    }[f.sort]

    sql = f"""
        WITH best AS (
            SELECT DISTINCT ON (o.product_id) {_BEST_OFFER_COLS}
            FROM gold_offers o
            {"WHERE " + " AND ".join(offer_where) if offer_where else ""}
            ORDER BY o.product_id, o.total ASC, o.rating DESC
        )
        SELECT p.product_id, p.title, p.brand, p.category, p.image, p.size_label, p.n_offers,
               p.min_total, p.max_total, b.store, b.price, b.total, b.true_disc, b.fake, b.rating,
               b.reviews, b.sold, b.stock, b.seller, b.seller_type,
               count(*) OVER () AS n_found
        FROM v_products p
        JOIN best b ON b.product_id = p.product_id
        {"WHERE " + " AND ".join(prod_where) if prod_where else ""}
        ORDER BY {order}
        LIMIT %s OFFSET %s
    """
    page = f.page
    args = offer_args + prod_args + (rel_args if f.sort == "relevan" else []) + [page_size, (page - 1) * page_size]
    rows = q(sql, args)
    total = rows[0]["n_found"] if rows else 0
    if not rows and page > 1:
        # Halaman di luar jangkauan (mis. filter berubah) -> hitung ulang total dan pakai halaman terakhir.
        count_args = offer_args + prod_args + (rel_args if f.sort == "relevan" else []) + [1, 0]
        probe = q(sql, count_args)
        total = probe[0]["n_found"] if probe else 0
        if total:
            f.page = math.ceil(total / page_size)
            return search_products(f, page_size)
    pages = max(math.ceil(total / page_size), 1)
    return {"items": [to_card(r) for r in rows], "total": total, "page": page, "pages": pages,
            "page_size": page_size}


def page_window(page, pages, width=1):
    """Nomor halaman untuk pagination: [1, 2, 3, None, 12] (None = '...')."""
    show = {1, pages} | {p for p in range(page - width, page + width + 1) if 1 <= p <= pages}
    if page <= 2:
        show |= {p for p in (2, 3) if p <= pages}
    out, prev = [], 0
    for p in sorted(show):
        if p - prev > 1:
            out.append(None)
        out.append(p)
        prev = p
    return out


def wishlisted_ids(user_id, product_ids):
    """Set product_id yang sudah ada di wishlist user (untuk mewarnai tombol hati)."""
    if not user_id or not product_ids:
        return set()
    rows = q("SELECT product_id FROM wishlist WHERE user_id = %s AND product_id = ANY(%s)",
             (user_id, list(product_ids)))
    return {r["product_id"] for r in rows}


# ---------------------------------------------------------------------------
# Data Home
# ---------------------------------------------------------------------------
_CHEAPEST_JOIN = """
    FROM v_products p
    JOIN gold_offers o ON o.product_id = p.product_id AND o.rank_total = 1 AND o.stock > 0
"""


def best_deal_today():
    """Satu penawaran dengan DISKON ASLI terbesar: termurah di produknya, stok ada, bukan diskon palsu,
    dari produk yang dijual minimal 2 toko. Disertai selisih terhadap rata-rata toko lain."""
    rows = q(f"""
        SELECT p.product_id, p.title, p.brand, p.category, p.image, p.size_label, p.n_offers,
               p.min_total, p.max_total, o.store, o.price, o.total, o.true_disc, o.fake, o.rating,
               o.reviews, o.sold, o.stock, o.seller, o.seller_type,
               (SELECT avg(x.total) FROM gold_offers x
                 WHERE x.product_id = p.product_id AND x.store <> o.store AND x.stock > 0) AS avg_others,
               (SELECT count(*) FROM gold_offers x
                 WHERE x.product_id = p.product_id AND x.store <> o.store AND x.stock > 0) AS n_others
        {_CHEAPEST_JOIN}
        WHERE o.fake = 0 AND p.n_offers >= 2 AND o.rating >= 4.3
        ORDER BY o.true_disc DESC, o.total ASC
        LIMIT 1
    """)
    if not rows:
        return None
    r = rows[0]
    card = to_card(r)
    card["avg_others"] = r["avg_others"]
    card["n_others"] = r["n_others"] or 0
    card["saving_vs_others"] = max(round((r["avg_others"] or r["total"]) - r["total"]), 0)
    return card


def top_deals(limit=4, exclude=()):
    """'Rekomendasi Terbaik': produk dengan selisih total bayar antar marketplace paling besar
    (max_total - min_total), rating baik, penawaran termurah bukan diskon palsu."""
    rows = q(f"""
        SELECT p.product_id, p.title, p.brand, p.category, p.image, p.size_label, p.n_offers,
               p.min_total, p.max_total, o.store, o.price, o.total, o.true_disc, o.fake, o.rating,
               o.reviews, o.sold, o.stock, o.seller, o.seller_type
        {_CHEAPEST_JOIN}
        WHERE p.n_offers >= 2 AND o.fake = 0 AND o.rating >= 4.5 AND NOT (p.product_id = ANY(%s))
        ORDER BY (p.max_total - p.min_total) / NULLIF(p.max_total, 0) DESC, o.reviews DESC
        LIMIT %s
    """, (list(exclude), limit))
    cards = []
    for r in rows:
        c = to_card(r)
        c["spread"] = round((r["max_total"] or 0) - (r["min_total"] or 0))
        cards.append(c)
    return cards


def trending(limit=4, exclude=()):
    """'Produk Sedang Tren': total terjual terbanyak di semua marketplace."""
    rows = q(f"""
        WITH s AS (SELECT product_id, sum(sold) AS sold_all FROM gold_offers GROUP BY product_id)
        SELECT p.product_id, p.title, p.brand, p.category, p.image, p.size_label, p.n_offers,
               p.min_total, p.max_total, o.store, o.price, o.total, o.true_disc, o.fake, o.rating,
               o.reviews, s.sold_all AS sold, o.stock, o.seller, o.seller_type
        {_CHEAPEST_JOIN}
        JOIN s ON s.product_id = p.product_id
        WHERE NOT (p.product_id = ANY(%s))
        ORDER BY s.sold_all DESC
        LIMIT %s
    """, (list(exclude), limit))
    return [to_card(r) for r in rows]


def category_counts():
    """Jumlah produk per kategori UI (untuk ubin Home)."""
    rows = q("SELECT category, count(*) AS n FROM v_products GROUP BY category")
    out = {}
    for r in rows:
        key = ui_category_of(r["category"])
        out[key] = out.get(key, 0) + r["n"]
    return out