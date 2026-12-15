"""BRONZE: generator data DUMMY untuk 4 marketplace (Shopee, Tokopedia, TikTok Shop, Lazada).
Semua harga/penjual/rating dibuat acak - BUKAN data resmi dan BUKAN hasil scraping."""
import csv, os, random, datetime as dt, statistics
from urllib.parse import quote
from common.paths import BRONZE
from pipeline.images import write_images

SIM_NOW = dt.datetime(2026, 12, 8, 14, 0)
POINTS, STEP = 84, 2            # 84 titik harga, tiap 2 jam = 7 hari
STORES = {
 "shopee":    dict(name="Shopee", color="#EE4D2D", domain="shopee.co.id", search="https://shopee.co.id/search?keyword=", ship=15000, free_thr=100000, service=1000, service_pct=0.005, v_amt=0, v_pct=0.05, v_cap=100000, v_min=300000, rating=4.7, cancel=0.02, fake=0.15, mult=0.98, flash=(20, 22)),
 "tokopedia": dict(name="Tokopedia", color="#03AC0E", domain="tokopedia.com", search="https://www.tokopedia.com/search?q=", ship=18000, free_thr=150000, service=2000, service_pct=0, v_amt=0, v_pct=0.04, v_cap=75000, v_min=250000, rating=4.8, cancel=0.015, fake=0.08, mult=1.00, flash=()),
 "tiktok":    dict(name="TikTok Shop", color="#111827", domain="tiktok.com", search="https://www.tiktok.com/search?q=", ship=10000, free_thr=75000, service=0, service_pct=0, v_amt=50000, v_pct=0, v_cap=0, v_min=500000, rating=4.3, cancel=0.07, fake=0.40, mult=0.94, flash=(22, 0)),
 "lazada":    dict(name="Lazada", color="#0F146D", domain="lazada.co.id", search="https://www.lazada.co.id/catalog/?q=", ship=20000, free_thr=200000, service=3000, service_pct=0, v_amt=150000, v_pct=0, v_cap=0, v_min=1000000, rating=4.5, cancel=0.04, fake=0.22, mult=1.02, flash=(12,)),
}
PH = [("6GB/128GB", 1), ("8GB/256GB", 1.15), ("12GB/256GB", 1.3), ("12GB/512GB", 1.55)]
LP = [("8GB/512GB", 1), ("16GB/512GB", 1.12), ("16GB/1TB", 1.3), ("32GB/1TB", 1.6)]
TB = [("4GB/64GB", 1), ("6GB/128GB", 1.12), ("8GB/256GB", 1.3)]
CL = [("Hitam", 1), ("Putih", 1), ("Biru", 1.02), ("Silver", 1.03)]
WT = [("42mm", 1), ("44mm", 1.05), ("46mm", 1.1)]
SH = [("EU40", 1), ("EU41", 1), ("EU42", 1), ("EU43", 1), ("EU44", 1)]
BG = [("20L", 1), ("23L", 1.1), ("30L", 1.3), ("40L", 1.55)]
HM = [("3.5L", 1), ("4.5L", 1.2), ("6L", 1.45)]
CM = [("64GB", 1), ("128GB", 1.06), ("256GB", 1.12)]
PB = [("10000mAh", 1), ("20000mAh", 1.7), ("30000mAh", 2.3)]
SS = [("256GB", 1), ("512GB", 1.6), ("1TB", 2.6), ("2TB", 4.6)]
TV = [("24 inch", 1), ("27 inch", 1.3), ("32 inch", 1.7), ("43 inch", 2.6), ("55 inch", 4.0)]
CATS = [  # kategori, kuota produk, jenis, (harga min, maks), opsi spek, rentang no model, sufiks, {merek: (tier, [seri])}
 ("Smartphone", 230, "phone", (1.8e6, 12e6), PH, (5, 99), ["", "", " 5G", " Pro", " Plus"], {"Samsung": (1.15, ["Galaxy A", "Galaxy M", "Galaxy S"]), "Xiaomi": (0.95, ["Redmi Note", "Redmi", "Poco X", "Poco F"]), "Oppo": (1, ["Reno", "A"]), "Vivo": (1, ["V", "Y", "T"]), "Realme": (0.9, ["C", "Narzo", "GT"]), "Infinix": (0.8, ["Hot", "Note", "Zero"]), "Tecno": (0.8, ["Spark", "Camon", "Pova"]), "Apple": (1.6, ["iPhone"])}),
 ("Laptop", 170, "laptop", (6e6, 22e6), LP, (3, 99), ["", " OLED", " Gaming"], {"ASUS": (1.05, ["Vivobook", "Zenbook", "TUF"]), "Acer": (0.95, ["Aspire", "Swift", "Nitro"]), "Lenovo": (1, ["IdeaPad", "ThinkPad", "Legion"]), "HP": (1, ["Pavilion", "Victus", "Envy"]), "Dell": (1.1, ["Inspiron", "Vostro", "XPS"]), "MSI": (1.1, ["Modern", "Katana", "Thin"])}),
 ("Tablet", 60, "tablet", (2e6, 9e6), TB, (3, 99), ["", " Pro", " Lite"], {"Samsung": (1.2, ["Galaxy Tab A", "Galaxy Tab S"]), "Xiaomi": (0.9, ["Pad"]), "Lenovo": (0.9, ["Tab M", "Tab P"]), "Apple": (1.7, ["iPad"]), "Huawei": (1, ["MatePad"])}),
 ("Audio", 120, "audio", (2.5e5, 5e6), CL, (2, 99), ["", " Pro", " Plus"], {"Sony": (1.4, ["WH", "WF", "SRS"]), "JBL": (1.1, ["Tune", "Live", "Flip"]), "Anker": (0.9, ["Soundcore Life", "Soundcore Liberty"]), "Samsung": (1.2, ["Galaxy Buds"]), "Baseus": (0.7, ["Bowie", "Encok"]), "Xiaomi": (0.6, ["Buds", "Redmi Buds"])}),
 ("Smartwatch", 80, "watch", (6e5, 8e6), WT, (2, 99), ["", " Pro", " Sport"], {"Garmin": (1.6, ["Venu", "Forerunner", "Vivoactive"]), "Amazfit": (0.8, ["GTR", "GTS", "Bip"]), "Xiaomi": (0.6, ["Watch", "Band"]), "Huawei": (1.1, ["Watch GT", "Watch Fit"]), "Apple": (2, ["Watch Series"])}),
 ("Keyboard & Mouse", 90, "keyboard", (1.5e5, 2.5e6), CL, (1, 99), ["", " Pro", " Wireless"], {"Logitech": (1.1, ["MX Keys", "MX Master", "K"]), "Keychron": (1.3, ["K", "Q"]), "Razer": (1.5, ["BlackWidow", "DeathAdder"]), "Rexus": (0.5, ["Daxa", "Legionare"]), "Fantech": (0.5, ["Maxfit", "Helios"])}),
 ("Sepatu", 120, "shoes", (3.5e5, 3e6), SH, (1, 99), ["", " Pro"], {"Nike": (1.3, ["Air Max", "Pegasus", "Dunk"]), "Adidas": (1.2, ["Ultraboost", "Superstar", "Samba"]), "ASICS": (1.1, ["Gel-Kayano", "Gel-Nimbus", "Novablast"]), "Puma": (0.9, ["RS-X", "Suede", "Velocity"]), "New Balance": (1.1, ["Fresh Foam", "574", "990"])}),
 ("Tas", 50, "bag", (2.5e5, 2.5e6), BG, (1, 99), [""], {"Thule": (2, ["Subterra", "Aptitude"]), "Eiger": (0.7, ["Riding", "Excursion"]), "Consina": (0.7, ["Tarebbi", "Cyclone"]), "Samsonite": (1.8, ["Guardit", "Elevation"])}),
 ("Peralatan Rumah", 70, "home", (4e5, 3e6), HM, (1, 99), ["", " Pro", " Digital"], {"Philips": (1.3, ["Airfryer HD", "Rice Cooker HD"]), "Xiaomi": (0.9, ["Smart Air Fryer", "Mi Cooker"]), "Sharp": (0.8, ["KN", "KS"]), "Panasonic": (1.1, ["NF", "SR"]), "Cosmos": (0.6, ["CAF", "CRJ"])}),
 ("Kamera", 30, "camera", (2e6, 15e6), CM, (2, 99), ["", " Pro", " Mini"], {"GoPro": (1.3, ["Hero"]), "DJI": (1.5, ["Osmo Action", "Pocket"]), "Sony": (1.5, ["ZV", "Alpha"]), "Canon": (1.4, ["EOS R", "PowerShot G"])}),
 ("Powerbank", 50, "powerbank", (1.5e5, 9e5), PB, (1, 99), ["", " Pro", " Fast"], {"Anker": (1.3, ["PowerCore", "Nano"]), "Baseus": (1, ["Adaman", "Blade"]), "Xiaomi": (0.8, ["Mi Power Bank"]), "Robot": (0.6, ["RT"])}),
 ("Penyimpanan", 60, "ssd", (2.5e5, 3e6), SS, (1, 999), ["", " Pro", " Plus"], {"Samsung": (1.3, ["T7", "970 Evo", "980"]), "WD": (1.1, ["Blue SN", "Black SN"]), "Kingston": (0.9, ["NV", "KC"]), "SanDisk": (1, ["Extreme", "Ultra"])}),
 ("TV & Monitor", 80, "tv", (7e5, 6e6), TV, (1, 99), ["", " Smart", " 4K"], {"LG": (1.2, ["UR", "UQ"]), "Samsung": (1.2, ["Crystal", "Odyssey"]), "TCL": (0.8, ["P", "C"]), "Xiaomi": (0.8, ["Mi TV A", "Mi TV P"]), "Polytron": (0.8, ["PLD", "PLM"])}),
]
EN = {"Hitam": "Black", "Putih": "White", "Biru": "Blue", "Silver": "Silver"}
NOISE = ["Garansi Resmi", "Original", "Ready Stock", "Official Store", "Free Ongkir", "Termurah"]
SELLERS = ["Gadget Jaya", "Mega Elektronik", "Sinar Digital", "Toko Teknologi", "Prima Gadget", "Duta Elektronik", "Citra Store", "Bintang Mobile", "Nusantara Tech", "Kios Digital"]
CITY = ["Jakarta Barat", "Jakarta Pusat", "Surabaya", "Bandung", "Tangerang", "Medan", "Semarang", "Bekasi"]

def build_catalog(rng):
    prods, pid = [], 0
    for cat, quota, kind, (lo, hi), opts, (n0, n1), sufs, brands in CATS:
        used, made, tries = set(), 0, 0
        while made < quota and tries < 20000:
            tries += 1
            brand = rng.choice(list(brands)); tier, series = brands[brand]; s = rng.choice(series)
            num = rng.randint(n0, n1)
            if (brand, s, num) in used: continue
            used.add((brand, s, num)); suf = rng.choice(sufs)
            model = f"{s} {num}{suf}"; base = lo * (hi / lo) ** rng.random() * tier
            k = rng.randint(2, min(4, len(opts))); start = rng.randint(0, len(opts) - k)
            for spec, mult in opts[start:start + k]:
                if made >= quota: break
                pid += 1; made += 1
                prods.append(dict(pid=f"P{pid:04d}", cat=cat, kind=kind, brand=brand, model=model, spec=spec,
                                  base=max(50000, round(base * mult, -3))))
    return prods

def spec_text(s, rng):
    if "/" in s:
        a, b = s.split("/"); return rng.choice([s, f"{a.replace('GB','')}/{b}", f"{a} {b}", f"{a} RAM {b}"])
    if s.endswith("mm"): return rng.choice([s, s[:-2] + " mm"])
    if s.endswith("mAh"): return rng.choice([s, s[:-3] + " mAh", s[:-3] + "mah"])
    if s.endswith("inch"): n = s.split()[0]; return rng.choice([s, n + "inch", n + " Inci"])
    if s.startswith("EU"): n = s[2:]; return rng.choice([f"Size {n}", f"EU {n}", f"Ukuran {n}"])
    if s in EN: return rng.choice([s, EN[s]])
    if s[-1] == "L" and s[:-1].replace(".", "").isdigit(): n = s[:-1]; return rng.choice([s, n + " L", n + " Liter", n.replace(".", ",") + "L"])
    if s[-2:] in ("GB", "TB"): n = s[:-2]; return rng.choice([s, f"{n} {s[-2:]}", f"{n}{s[-2:].lower()}"])
    return s

def make_title(store, p, rng):
    m, b = p["model"], p["brand"]; sp = spec_text(p["spec"], rng); n = rng.choice(NOISE)
    if store == "shopee": t = f"{b} {m} {sp} {n}"
    elif store == "tokopedia": t = f"{b} {m} - {sp} {rng.choice(['Garansi Resmi', 'Official Store', 'Original'])}"
    elif store == "tiktok": t = f"{rng.choice(['PROMO', 'Flash Sale', 'Murah'])} {b} {m} {sp} {rng.choice(['Free Ongkir', 'Termurah'])}"
    else: t = f"{b} {m} ({sp}) {rng.choice(['- Garansi Resmi', 'Baru Segel', 'Original'])}".upper()
    if rng.random() < 0.05:  # typo
        w = t.split(" "); i = rng.randrange(len(w))
        if len(w[i]) > 6 and w[i].isalpha():
            j = rng.randrange(1, len(w[i]) - 1); w[i] = w[i][:j] + w[i][j+1:]
        t = " ".join(w)
    return t

def _flash(ts, st): return 0.88 if ts.hour in st["flash"] else 1.0

def generate(seed=42):
    rng = random.Random(seed); os.makedirs(BRONZE, exist_ok=True)
    prods = build_catalog(rng); write_images(prods)
    start = SIM_NOW - dt.timedelta(hours=STEP * (POINTS - 1))
    listings, hist, tm, tf = [], [], [], []; lid = 0
    for p in prods:
        sts = [s for s in STORES if rng.random() < 0.82]
        while len(sts) < 2: sts = rng.sample(list(STORES), rng.randint(2, 4))
        for s in sts:
            st = STORES[s]; lid += 1; L = f"L{lid:05d}"
            P = p["base"] * st["mult"] * (1 + rng.uniform(-0.03, 0.03)); kind, strike = "plain", None
            if rng.random() < 0.6: kind = rng.choice(["fake_static", "fake_raise"]) if rng.random() < st["fake"] else "real"
            d = rng.uniform(0.08, 0.3)
            if kind == "real": strike = P; P *= 1 - d
            elif kind.startswith("fake"): strike = P * rng.uniform(1.2, 1.6)
            official = rng.random() < (0.35 if s in ("tokopedia", "lazada") else 0.25)
            seller = f"{p['brand']} Official Store" if official else f"{rng.choice(SELLERS)} {rng.choice(CITY).split()[0]}"
            title = make_title(s, p, rng); sold = int(rng.lognormvariate(5, 1.3))
            rating = round(min(5, max(3.6, rng.gauss(st["rating"], 0.2))), 1)
            listings.append([L, s, title, round(strike) if strike else "", p["brand"], p["cat"], f"images/produk/{p['pid']}.svg",
                             st["search"] + quote(title, safe=""), seller, "official" if official else rng.choice(["power", "regular"]),
                             rng.choice(CITY), sold, rating, int(sold * rng.uniform(0.1, 0.35))])
            tm.append([L, p["pid"]]); tf.append([L, int(kind.startswith("fake"))])
            for h in range(POINTS):
                ts = start + dt.timedelta(hours=STEP * h)
                if kind == "real": lvl = strike if h < POINTS - 18 else P
                elif kind == "fake_raise" and POINTS - 30 <= h < POINTS - 18: lvl = strike * 0.98
                else: lvl = P
                pr = lvl * _flash(ts, st) * (1 + rng.gauss(0, 0.004))
                stock = max(0, int(rng.gauss(60, 35))) if rng.random() > 0.015 else 0
                hist.append([L, ts.strftime("%Y-%m-%d %H:%M"), round(pr / 100) * 100, stock])
    for r in rng.sample(hist, int(len(hist) * 0.005)): hist.append(list(r))      # duplikat
    for r in rng.sample(hist, int(len(hist) * 0.003)): r[2] = rng.choice(["", "-1", "0", "N/A"])  # rusak
    def w(fn, head, rows):
        with open(os.path.join(BRONZE, fn), "w", newline="", encoding="utf-8") as f:
            cw = csv.writer(f); cw.writerow(head); cw.writerows(rows)
    keys = ["name", "color", "domain", "ship", "free_thr", "service", "service_pct", "v_amt", "v_pct", "v_cap", "v_min", "rating", "cancel"]
    w("stores.csv", ["store"] + keys, [[s] + [v[k] for k in keys] for s, v in STORES.items()])
    w("listings.csv", ["listing_id", "store", "raw_title", "strike_price", "brand", "category", "image", "product_url",
                       "seller_name", "seller_type", "ship_from", "sold", "rating", "reviews"], listings)
    w("price_history.csv", ["listing_id", "ts", "price", "stock"], hist)
    w("truth_matches.csv", ["listing_id", "product"], tm); w("truth_fake.csv", ["listing_id", "is_fake"], tf)
    w("truth_products.csv", ["product", "category", "brand", "model", "spec"], [[p["pid"], p["cat"], p["brand"], p["model"], p["spec"]] for p in prods])
    return len(prods), len(listings), len(hist)

def tick(rng=None):
    """Mode Server: tambah 1 titik harga & stok baru (+2 jam) untuk semua listing."""
    rng = rng or random.Random(); p = os.path.join(BRONZE, "price_history.csv")
    store_of = {r["listing_id"]: r["store"] for r in csv.DictReader(open(os.path.join(BRONZE, "listings.csv"), encoding="utf-8"))}
    by = {}
    for r in csv.DictReader(open(p, encoding="utf-8")):
        try: by.setdefault(r["listing_id"], []).append((r["ts"], float(r["price"]), int(r["stock"])))
        except ValueError: pass
    new = []
    for L, h in by.items():
        h.sort(); st = STORES[store_of[L]]
        ts = dt.datetime.strptime(h[-1][0], "%Y-%m-%d %H:%M") + dt.timedelta(hours=STEP)
        ref = statistics.median([x[1] for x in h[-36:] if int(x[0][11:13]) not in st["flash"]] or [h[-1][1]])
        pr = ref * _flash(ts, st) * (1 + rng.gauss(0, 0.006))
        stock = max(0, h[-1][2] - rng.randint(0, 4)) if rng.random() > 0.02 else 0
        new.append([L, ts.strftime("%Y-%m-%d %H:%M"), round(pr / 100) * 100, stock])
    with open(p, "a", newline="", encoding="utf-8") as f: csv.writer(f).writerows(new)
    return len(new)
