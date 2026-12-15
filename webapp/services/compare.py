"""Perbandingan harga satu produk antar marketplace (halaman /bandingkan/<id>).

Logika dipindah dari halaman lama compare / timing / fake / stores:
  - offer per toko + rincian biaya (harga, ongkir, biaya layanan, voucher) = total bayar
  - TER (Total Efektif Terkoreksi Risiko) = total x (1 + 20% x (1 - trust) + 3% bila diskon palsu)
  - riwayat harga 7 hari (gold_history) untuk grafik
  - saran waktu beli (gold_timing)
  - produk serupa (kategori sama, harga berdekatan)
"""
from datetime import datetime, timedelta

from webapp.db import q, q1
from webapp.services.categories import UI_CATEGORIES, store_label, ui_category_of, ui_label_of
from webapp.services.search import to_card

TER_NOTE = ("TER (Total Efektif Terkoreksi Risiko) = total bayar × (1 + 20% × (1 − trust toko) "
            "+ 3% bila diskon dicurigai palsu). Makin kecil makin aman dan hemat.")


# ---------------------------------------------------------------------------
# Produk
# ---------------------------------------------------------------------------
def get_product(product_id):
    """Baris gold_products + total terjual semua toko, atau None."""
    return q1(
        """SELECT p.*, (SELECT coalesce(sum(sold), 0) FROM gold_offers o WHERE o.product_id = p.product_id) AS sold_all,
                  (SELECT max(reviews) FROM gold_offers o WHERE o.product_id = p.product_id) AS max_reviews
           FROM v_products p WHERE p.product_id = %s""",
        (product_id,))


def top_deal_product_id():
    """Produk yang dibuka saat /bandingkan tanpa id: selisih total bayar antar toko terbesar."""
    row = q1(
        """SELECT p.product_id FROM v_products p
           WHERE p.n_offers >= 2 AND p.max_total > 0
           ORDER BY (p.max_total - p.min_total) / p.max_total DESC, p.product_id LIMIT 1""")
    return row["product_id"] if row else None


def spec_tiles(product, summary):
    """Empat ubin ringkasan di bawah judul (data simulasi tidak punya spesifikasi teknis)."""
    return [
        {"label": "Varian", "value": product.get("size_label") or "Standar"},
        {"label": "Merek", "value": product.get("brand") or "-"},
        {"label": "Jumlah Penawaran", "value": f'{summary["n_available"]} dari {summary["n_offers"]} marketplace'},
        {"label": "Total Terjual", "value": f'{int(product.get("sold_all") or 0):,}'.replace(",", ".") + " unit"},
    ]


# ---------------------------------------------------------------------------
# Penawaran per toko
# ---------------------------------------------------------------------------
def get_offers(product_id):
    """Semua penawaran produk + data toko, diurutkan: stok ada dulu, lalu total bayar termurah."""
    rows = q(
        """SELECT o.*, s.name AS store_name, s.color AS store_color, s.trust, s.rating AS store_rating,
                  s.fake_rate AS store_fake_rate
           FROM gold_offers o JOIN gold_stores s ON s.store = o.store
           WHERE o.product_id = %s
           ORDER BY (o.stock = 0), o.total ASC, o.ter ASC""",
        (product_id,))
    for r in rows:
        r["store_label"] = store_label(r["store"])
        r["available"] = (r["stock"] or 0) > 0
        r["free_ship"] = (r["ship"] or 0) == 0
        r["discount_pct"] = int(round((r["true_disc"] or 0) * 100))
        r["claimed_pct"] = int(round((r["claimed_disc"] or 0) * 100))
        r["fake"] = bool(r["fake"])
    return rows


def summarize(offers):
    """Ringkasan harga + penawaran terbaik berdasarkan total bayar dan berdasarkan TER."""
    avail = [o for o in offers if o["available"]]
    pool = avail or offers
    s = {"n_offers": len(offers), "n_available": len(avail), "best": None, "best_ter": None,
         "min": None, "max": None, "avg": None, "saving": 0, "ter_differs": False, "none_available": not avail}
    if not pool:
        return s
    totals = [o["total"] for o in pool]
    best = min(pool, key=lambda o: (o["total"], o["ter"]))
    best_ter = min(pool, key=lambda o: (o["ter"], o["total"]))
    s.update(best=best, best_ter=best_ter, min=min(totals), max=max(totals), avg=sum(totals) / len(totals))
    s["saving"] = round(s["max"] - s["min"])
    s["ter_differs"] = best_ter["store"] != best["store"]
    for o in offers:
        o["is_best"] = o["store"] == best["store"] and o["available"]
        o["is_best_ter"] = o["store"] == best_ter["store"] and o["available"]
        o["extra_vs_best"] = round(o["total"] - best["total"])
    return s


def seller_label(o):
    """'Official' / 'Power Merchant' / 'Toko Reguler' + nama penjual."""
    kind = {"official": "Official Store", "power": "Power Merchant"}.get(o.get("seller_type"), "Penjual Reguler")
    return o.get("seller") or kind, kind


# ---------------------------------------------------------------------------
# Riwayat harga (grafik)
# ---------------------------------------------------------------------------
def get_history(product_id):
    """Seri harga per toko untuk grafik: list of {store, label, color, points:[[iso, harga], ...]}."""
    rows = q(
        """SELECT h.store, h.start_ts, h.step_h, h.prices, s.color
           FROM gold_history h JOIN gold_stores s ON s.store = h.store
           WHERE h.product_id = %s ORDER BY h.store""",
        (product_id,))
    series = []
    for r in rows:
        try:
            start = datetime.strptime(r["start_ts"], "%Y-%m-%d %H:%M")
            step = timedelta(hours=int(r["step_h"] or 1))
            prices = [float(x) for x in (r["prices"] or "").split(",") if x != ""]
        except (TypeError, ValueError):
            continue
        if not prices:
            continue
        series.append({
            "store": r["store"],
            "label": store_label(r["store"]),
            "color": r["color"] or "#1765D1",
            "points": [[(start + step * i).strftime("%Y-%m-%dT%H:%M"), round(p)] for i, p in enumerate(prices)],
        })
    return series


def history_stats(series):
    allp = [p[1] for s in series for p in s["points"]]
    if not allp:
        return None
    first = min(s["points"][0][0] for s in series)
    last = max(s["points"][-1][0] for s in series)
    return {"min": min(allp), "max": max(allp), "from": first, "to": last, "n_series": len(series)}


# ---------------------------------------------------------------------------
# Saran waktu beli
# ---------------------------------------------------------------------------
def get_timing(product_id):
    """gold_timing per toko, urut total bayar. Teks advice dipecah jadi verdict (BELI/TUNGGU) + keterangan."""
    rows = q(
        """SELECT t.*, o.total, o.stock FROM gold_timing t
           JOIN gold_offers o ON o.product_id = t.product_id AND o.store = t.store
           WHERE t.product_id = %s ORDER BY (o.stock = 0), o.total""",
        (product_id,))
    for r in rows:
        advice = r.get("advice") or ""
        head, _, rest = advice.partition(":")
        wait = head.strip().upper().startswith("TUNGGU")
        if wait:
            r["verdict"], r["detail"] = "TUNGGU", advice[len("TUNGGU"):].strip()
        elif head.strip().upper().startswith("BELI"):
            r["verdict"], r["detail"] = "BELI SEKARANG", rest.strip()
        else:
            r["verdict"], r["detail"] = ("BELI SEKARANG", advice)
        r["wait"] = r["verdict"] == "TUNGGU"
        r["store_label"] = store_label(r["store"])
        r["best_hour_label"] = f'{int(r["best_hour"] or 0):02d}:00'
        r["saving_pct"] = round((r["saving"] or 0) * 100)
        r["gap_vs_median"] = round((r["current_price"] or 0) - (r["median"] or 0))
    return rows


def timing_headline(timing, best_offer):
    """Satu kalimat saran untuk penawaran terbaik (toko termurah)."""
    if not timing:
        return None
    pick = next((t for t in timing if best_offer and t["store"] == best_offer["store"]), timing[0])
    return pick


# ---------------------------------------------------------------------------
# Produk serupa
# ---------------------------------------------------------------------------
def similar_products(product, limit=4):
    """Produk sekategori dengan harga berdekatan; tampilkan toko termurahnya."""
    rows = q(
        """SELECT p.product_id, p.title, p.brand, p.category, p.image, p.size_label, p.n_offers, p.min_total, p.max_total,
                  o.store, o.price, o.total, o.true_disc, o.fake, o.rating, o.reviews, o.sold, o.stock, o.seller, o.seller_type
           FROM v_products p
           JOIN gold_offers o ON o.product_id = p.product_id AND o.rank_total = 1 AND o.stock > 0
           WHERE p.category = %s AND p.product_id <> %s
           ORDER BY abs(ln(greatest(p.min_total, 1)) - ln(greatest(%s, 1))), p.product_id
           LIMIT %s""",
        (product["category"], product["product_id"], product["min_total"] or 1, limit))
    return [to_card(r) for r in rows]


def category_label(product):
    return ui_label_of(product.get("category"))


def ui_category(product):
    key = ui_category_of(product.get("category"))
    return key, UI_CATEGORIES[key]["label"]