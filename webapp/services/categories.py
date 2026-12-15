"""Peta kategori UI <-> 13 kategori database, plus peta marketplace UI <-> kode toko.

UI memakai 5 kategori (Elektronik, Handphone, Aksesoris, Rumah, Olahraga).
Database Gold punya 13 kategori; tiap kategori DB masuk tepat ke SATU kategori UI.
"""

# ---------------------------------------------------------------------------
# Kategori
# ---------------------------------------------------------------------------
UI_CATEGORIES = {
    # key UI      label tampilan            ikon lucide     kategori di gold_products
    "Elektronik": {"label": "Elektronik", "icon": "laptop",
                   "db": ["Laptop", "TV & Monitor", "Kamera"]},
    "Handphone": {"label": "Handphone & Tablet", "icon": "smartphone",
                  "db": ["Smartphone", "Tablet"]},
    "Aksesoris": {"label": "Aksesoris", "icon": "headphones",
                  "db": ["Audio", "Keyboard & Mouse", "Powerbank", "Penyimpanan", "Tas"]},
    "Rumah": {"label": "Peralatan Rumah", "icon": "home",
              "db": ["Peralatan Rumah"]},
    "Olahraga": {"label": "Olahraga", "icon": "dumbbell",
                 "db": ["Sepatu", "Smartwatch"]},
}

# Kebalikannya: kategori DB -> kategori UI
DB_TO_UI = {db_cat: ui for ui, info in UI_CATEGORIES.items() for db_cat in info["db"]}

# Ubin kategori di Home (8 ubin sesuai desain). Ubin tanpa data simulasi
# (Fashion, Kecantikan, Buku) tetap ditampilkan; tautannya membuka /cari dengan
# kata kunci, yang akan menampilkan keadaan kosong bila tidak ada produk.
HOME_TILES = [
    {"label": "Elektronik", "icon": "laptop", "anchor": "kategori-elektronik", "kategori": "Elektronik"},
    {"label": "Handphone & Tablet", "icon": "smartphone", "anchor": "kategori-hp", "kategori": "Handphone"},
    {"label": "Aksesoris", "icon": "headphones", "anchor": "kategori-aksesoris", "kategori": "Aksesoris"},
    {"label": "Peralatan Rumah", "icon": "home", "anchor": "kategori-rumah", "kategori": "Rumah"},
    {"label": "Fashion", "icon": "shirt", "anchor": "kategori-fashion", "q": "Fashion"},
    {"label": "Kecantikan & Perawatan", "icon": "sparkles", "anchor": "kategori-kecantikan", "q": "Kecantikan"},
    {"label": "Olahraga", "icon": "dumbbell", "anchor": "kategori-olahraga", "kategori": "Olahraga"},
    {"label": "Buku & Alat Tulis", "icon": "book-open", "anchor": "kategori-buku", "q": "Buku"},
]

# Kata kunci pencarian yang berarti kategori (dicocokkan per kata, huruf kecil).
QUERY_SYNONYMS = {
    "hp": ["Smartphone"], "handphone": ["Smartphone"], "ponsel": ["Smartphone"], "smartphone": ["Smartphone"],
    "tablet": ["Tablet"], "tab": ["Tablet"],
    "earphone": ["Audio"], "headphone": ["Audio"], "headset": ["Audio"], "tws": ["Audio"],
    "earbuds": ["Audio"], "speaker": ["Audio"], "audio": ["Audio"],
    "laptop": ["Laptop"], "notebook": ["Laptop"],
    "tv": ["TV & Monitor"], "monitor": ["TV & Monitor"], "televisi": ["TV & Monitor"],
    "kamera": ["Kamera"], "camera": ["Kamera"],
    "keyboard": ["Keyboard & Mouse"], "mouse": ["Keyboard & Mouse"],
    "powerbank": ["Powerbank"], "ssd": ["Penyimpanan"], "flashdisk": ["Penyimpanan"], "hdd": ["Penyimpanan"],
    "tas": ["Tas"], "ransel": ["Tas"], "backpack": ["Tas"], "koper": ["Tas"],
    "sepatu": ["Sepatu"], "sneakers": ["Sepatu"], "running": ["Sepatu"],
    "smartwatch": ["Smartwatch"], "jam": ["Smartwatch"],
    "airfryer": ["Peralatan Rumah"], "rice": ["Peralatan Rumah"], "blender": ["Peralatan Rumah"],
    "kipas": ["Peralatan Rumah"], "rumah": ["Peralatan Rumah"],
}


def ui_category_of(db_category):
    """Kategori DB -> key kategori UI (default 'Aksesoris' untuk kategori baru yang belum dipetakan)."""
    return DB_TO_UI.get(db_category, "Aksesoris")


def ui_label_of(db_category):
    return UI_CATEGORIES[ui_category_of(db_category)]["label"]


def db_categories_for(ui_keys):
    """List key UI -> list kategori DB (unik, urutan tetap). Key tak dikenal diabaikan."""
    out = []
    for key in ui_keys or []:
        for cat in UI_CATEGORIES.get(key, {}).get("db", []):
            if cat not in out:
                out.append(cat)
    return out


def categories_for_word(word):
    return QUERY_SYNONYMS.get((word or "").lower(), [])


# ---------------------------------------------------------------------------
# Marketplace
# ---------------------------------------------------------------------------
# Kode toko di gold_offers/gold_stores -> label UI
STORE_LABELS = {"shopee": "Shopee", "tokopedia": "Tokopedia", "lazada": "Lazada", "tiktok": "TikTok Shop"}

# Label/nilai UI -> kode toko. 'Blibli' (ada di desain Rekomendasi) dipetakan ke
# TikTok Shop karena data simulasi tidak punya Blibli.
UI_TO_STORE = {
    "shopee": "shopee", "tokopedia": "tokopedia", "lazada": "lazada",
    "tiktok": "tiktok", "tiktok shop": "tiktok", "tiktokshop": "tiktok", "blibli": "tiktok",
}


def store_code(value):
    """'TikTok Shop' / 'tiktok' / 'Blibli' -> 'tiktok'; tidak dikenal -> None."""
    return UI_TO_STORE.get((value or "").strip().lower())


def store_codes(values):
    out = []
    for v in values or []:
        code = store_code(v)
        if code and code not in out:
            out.append(code)
    return out


def store_label(code):
    return STORE_LABELS.get(code, (code or "").title())
