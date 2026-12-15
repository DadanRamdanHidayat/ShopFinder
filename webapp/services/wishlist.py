"""Wishlist user demo (tabel wishlist di Neon, TANPA foreign key ke gold_products).

Saat produk disimpan, total bayar termurah saat itu dicatat di kolom added_price.
Status harga di halaman Wishlist dibandingkan dengan harga termurah SEKARANG:
    turun  : harga sekarang >= 1% lebih murah dari added_price
    naik   : harga sekarang >= 1% lebih mahal
    stabil : selisih < 1%
Produk yang hilang dari Gold (setelah rebuild) disaring saat query, barisnya tetap aman.
"""
from webapp.db import execute, q, q1, scalar
from webapp.services.categories import store_label

STABLE_TOLERANCE = 0.01
SORTS = ("all", "lowest", "rating", "recent")

_BEST_OFFER = """
    LEFT JOIN LATERAL (
        SELECT o.store, o.total, o.price, o.rating, o.reviews, o.stock, o.true_disc, o.seller_type
        FROM gold_offers o WHERE o.product_id = w.product_id
        ORDER BY (o.stock = 0), o.total ASC, o.ter ASC LIMIT 1
    ) b ON TRUE
"""


class ProductNotFound(LookupError):
    pass


def price_status(added_price, current):
    """('turun'|'naik'|'stabil', selisih_rupiah_positif)."""
    if not added_price or not current:
        return "stabil", 0
    diff = round(current - added_price)
    if added_price and abs(diff) / added_price >= STABLE_TOLERANCE:
        return ("turun", -diff) if diff < 0 else ("naik", diff)
    return "stabil", 0


def list_items(user_id):
    """Daftar wishlist (urut ditambahkan: terlama dulu; 'order' = urutan itu, 1..n)."""
    rows = q(f"""
        SELECT w.wishlist_id, w.product_id, w.added_price, w.created_at,
               p.title, p.brand, p.category, p.image, p.size_label, p.n_offers, p.min_total,
               b.store, b.total, b.price, b.rating, b.reviews, b.stock, b.true_disc, b.seller_type
        FROM wishlist w
        JOIN v_products p ON p.product_id = w.product_id
        {_BEST_OFFER}
        WHERE w.user_id = %s
        ORDER BY w.created_at, w.wishlist_id
    """, (user_id,))
    items = []
    for i, r in enumerate(rows, 1):
        current = r["total"] if r["total"] is not None else r["min_total"]
        status, diff = price_status(r["added_price"], current)
        items.append({
            "product_id": r["product_id"],
            "order": i,
            "title": r["title"],
            "full_title": f'{r["title"]} {r["size_label"]}'.strip() if r["size_label"] else r["title"],
            "image": r["image"],
            "store": r["store"],
            "store_label": store_label(r["store"]) if r["store"] else "-",
            "current": current,
            "added_price": r["added_price"],
            "status": status,
            "diff": diff,
            "rating": r["rating"] or 0,
            "in_stock": (r["stock"] or 0) > 0,
            "added_at": r["created_at"],
        })
    return items


def count(user_id):
    """Jumlah produk yang masih ada di Gold."""
    return scalar("""SELECT count(*) FROM wishlist w JOIN v_products p ON p.product_id = w.product_id
                     WHERE w.user_id = %s""", (user_id,), default=0)


def price_drop_count(user_id):
    """Jumlah produk wishlist yang harganya turun (untuk badge lonceng). 0 bila notifikasi dimatikan."""
    if not user_id:
        return 0
    pref = q1("SELECT notif_price_drop FROM user_prefs WHERE user_id = %s", (user_id,))
    if pref is not None and not pref["notif_price_drop"]:
        return 0
    return sum(1 for it in list_items(user_id) if it["status"] == "turun")


def _current_total(product_id):
    row = q1("""SELECT total FROM gold_offers WHERE product_id = %s
                ORDER BY (stock = 0), total ASC LIMIT 1""", (product_id,))
    return row["total"] if row else None


def is_saved(user_id, product_id):
    return bool(scalar("SELECT 1 FROM wishlist WHERE user_id = %s AND product_id = %s", (user_id, product_id)))


def add(user_id, product_id):
    """Simpan produk (idempoten). Mengembalikan True bila baris baru dibuat."""
    if not scalar("SELECT 1 FROM v_products WHERE product_id = %s", (product_id,)):
        raise ProductNotFound(f"Produk {product_id} tidak ditemukan.")
    n = execute(
        """INSERT INTO wishlist (user_id, product_id, added_price) VALUES (%s, %s, %s)
           ON CONFLICT (user_id, product_id) DO NOTHING""",
        (user_id, product_id, _current_total(product_id)))
    return n > 0


def remove(user_id, product_id):
    """Hapus produk. Mengembalikan True bila ada yang terhapus."""
    return execute("DELETE FROM wishlist WHERE user_id = %s AND product_id = %s", (user_id, product_id)) > 0


def toggle(user_id, product_id):
    """Balik status simpan. Mengembalikan True bila SEKARANG tersimpan."""
    if remove(user_id, product_id):
        return False
    add(user_id, product_id)
    return True