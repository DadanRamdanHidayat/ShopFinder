"""Menerapkan perubahan admin atas parameter toko (tabel store_overrides) ke tabel Gold di Neon.

Perubahan nilai toko (trust, ongkir, biaya layanan, voucher) memengaruhi total bayar, TER, dan peringkat
tiap penawaran toko itu, jadi semuanya dihitung ulang dengan rumus yang sama seperti pipeline
(common/costs.py dan gold.py). Dipanggil:
  - dari dashboard admin saat menyimpan perubahan toko, dan
  - otomatis di akhir `pipeline.run --to-neon` agar perubahan tidak tertimpa data baru.
"""
import os
import sys
from collections import defaultdict

from psycopg.rows import dict_row

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.costs import store_cost  # noqa: E402

FIELDS = ("trust", "ship", "free_thr", "service", "service_pct", "v_amt", "v_pct", "v_cap", "v_min")


def _rerank(cur, product_ids):
    if not product_ids:
        return
    rows = cur.execute(
        "SELECT listing_id, product_id, total, ter, stock FROM gold_offers "
        "WHERE product_id = ANY(%s) ORDER BY product_id, listing_id", (list(product_ids),)).fetchall()
    by = defaultdict(list)
    for r in rows:
        by[r["product_id"]].append(r)
    offer_updates, product_updates = [], []
    for pid, offers in by.items():
        available = [r for r in offers if r["stock"] > 0]
        rank_total = {r["listing_id"]: i for i, r in enumerate(sorted(available, key=lambda z: z["total"]), 1)}
        rank_ter = {r["listing_id"]: i for i, r in enumerate(sorted(available, key=lambda z: z["ter"]), 1)}
        for r in offers:
            offer_updates.append((rank_total.get(r["listing_id"], 0), rank_ter.get(r["listing_id"], 0), r["listing_id"]))
        totals = [r["total"] for r in available] or [0]
        product_updates.append((min(totals), max(totals), pid))
    cur.executemany("UPDATE gold_offers SET rank_total = %s, rank_ter = %s WHERE listing_id = %s", offer_updates)
    cur.executemany("UPDATE gold_products SET min_total = %s, max_total = %s WHERE product_id = %s", product_updates)


def apply_store(conn, store, values):
    """Tulis nilai override ke gold_stores lalu hitung ulang penawaran toko `store`. Return jumlah penawaran."""
    cur = conn.cursor(row_factory=dict_row)
    sets = {k: v for k, v in (values or {}).items() if k in FIELDS and v is not None}
    if sets:
        cur.execute("UPDATE gold_stores SET " + ", ".join(f"{k} = %s" for k in sets) + " WHERE store = %s",
                    [*sets.values(), store])
    st = cur.execute("SELECT * FROM gold_stores WHERE store = %s", (store,)).fetchone()
    if not st:
        return 0
    trust = st["trust"] or 0
    offers = cur.execute("SELECT listing_id, product_id, price, fake FROM gold_offers WHERE store = %s",
                         (store,)).fetchall()
    rows = []
    for o in offers:
        c = store_cost(o["price"], st)
        ter = round(c["total"] * (1 + (1 - trust / 100) * 0.20 + (0.03 if o["fake"] else 0)))
        rows.append((c["subtotal"], c["ship"], c["service"], c["voucher"], c["total"], ter, o["listing_id"]))
    cur.executemany("UPDATE gold_offers SET subtotal = %s, ship = %s, service = %s, voucher = %s, "
                    "total = %s, ter = %s WHERE listing_id = %s", rows)
    _rerank(cur, {o["product_id"] for o in offers})
    return len(rows)


def apply_all_overrides(conn):
    """Terapkan semua baris store_overrides. Aman dipanggil walau tabelnya belum ada. Return {store: n_penawaran}."""
    if conn.execute("SELECT to_regclass('store_overrides')").fetchone()[0] is None:
        return {}
    cur = conn.cursor(row_factory=dict_row)
    out = {}
    for row in cur.execute("SELECT * FROM store_overrides").fetchall():
        out[row["store"]] = apply_store(conn, row["store"], row)
    return out