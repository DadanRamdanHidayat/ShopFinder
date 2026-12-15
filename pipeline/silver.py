"""SILVER: bersihkan judul, ekstrak spesifikasi (RAM/penyimpanan/ukuran/warna), buang noise."""
import csv, os, re, statistics
from common.paths import BRONZE, SILVER

TOK = re.compile(r"(\d+)\s*(?:gb)?\s*/\s*(\d+)\s*(gb|tb)", re.I)                       # 8/256GB, 8GB/256GB
GEN = re.compile(r"(\d+(?:[.,]\d+)?)\s*(gb|tb|mah|inch|inci|liter|l|mm)\b", re.I)       # 256GB, 4,1L, 55 inci
SZ = re.compile(r"\b(?:size|eu|ukuran)\s*(\d{2})\b", re.I)                              # Size 42
COLOR = {"hitam": "hitam", "black": "hitam", "putih": "putih", "white": "putih", "biru": "biru", "blue": "biru", "silver": "silver"}
STOP = {"promo", "original", "ori", "murah", "termurah", "resmi", "garansi", "ready", "stock", "official", "store", "free",
        "ongkir", "flash", "sale", "baru", "segel", "ram", "rom", "ssd", "gratis"}

def extract_spec(t):
    toks = []
    def tk(m):
        toks.extend([f"{m.group(1)}gb", f"{m.group(2)}{m.group(3).lower()}"]); return " "
    def gn(m):
        u = m.group(2).lower(); u = {"liter": "l", "inci": "inch"}.get(u, u)
        toks.append(m.group(1).replace(",", ".") + u); return " "
    t = TOK.sub(tk, t); t = GEN.sub(gn, t)
    t = SZ.sub(lambda m: (toks.append("eu" + m.group(1)), " ")[1], t)
    for w in re.findall(r"[A-Za-z]+", t):
        if w.lower() in COLOR: toks.append(COLOR[w.lower()])
    return sorted(set(toks)), t

def label(toks):
    mem = [x for x in toks if x[-2:] in ("gb", "tb") and x[:-2].isdigit()]
    if len(mem) == 2: return "/".join(x.upper() for x in sorted(mem, key=lambda x: (x[-2:] == "tb", int(x[:-2]))))
    return " ".join(x.upper() if x[-1] != "h" else x[:-3] + "mAh" for x in toks) if toks else "-"

def clean(t):
    words = re.sub(r"[^A-Za-z0-9 ]", " ", t).split()
    return [w for w in words if w.lower() not in STOP and w.lower() not in COLOR]

def _read(fn): return list(csv.DictReader(open(os.path.join(BRONZE, fn), encoding="utf-8")))
def _write(fn, head, rows):
    with open(os.path.join(SILVER, fn), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(rows)

def build_silver():
    os.makedirs(SILVER, exist_ok=True); seen, hist = set(), {}
    for r in _read("price_history.csv"):
        try: p = float(r["price"]); s = int(r["stock"])
        except ValueError: continue
        if p <= 0 or (r["listing_id"], r["ts"]) in seen: continue
        seen.add((r["listing_id"], r["ts"])); hist.setdefault(r["listing_id"], []).append((r["ts"], p, s))
    hrows = []
    for L, h in hist.items():
        med = statistics.median(x[1] for x in h)
        hist[L] = h = sorted(x for x in h if 0.3 * med <= x[1] <= 3 * med); hrows += [[L, *x] for x in h]
    out = []
    for r in _read("listings.csv"):
        L = r["listing_id"]
        if not hist.get(L): continue
        toks, rest = extract_spec(r["raw_title"]); words = clean(rest)
        price, stock = hist[L][-1][1], hist[L][-1][2]
        out.append([L, r["store"], r["raw_title"], " ".join(words).lower(), " ".join(words), "|".join(toks), label(toks),
                    r["brand"], r["category"], r["image"], r["product_url"], r["seller_name"], r["seller_type"], r["ship_from"],
                    r["sold"], r["rating"], r["reviews"], price, r["strike_price"], stock])
    _write("listings.csv", ["listing_id", "store", "raw_title", "clean_title", "display_title", "spec_key", "size_label", "brand",
                            "category", "image", "product_url", "seller_name", "seller_type", "ship_from", "sold", "rating",
                            "reviews", "price", "strike_price", "stock"], out)
    _write("history.csv", ["listing_id", "ts", "price", "stock"], hrows)
    st = _read("stores.csv"); _write("stores.csv", list(st[0].keys()), [list(r.values()) for r in st])
    return len(out)
