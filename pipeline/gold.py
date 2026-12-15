"""GOLD: entity matching (MinHash+LSH + aturan keras), biaya total, diskon palsu, trust, waktu beli, TER."""
import csv, os, random, sqlite3, statistics, zlib, difflib, datetime as dt
from collections import defaultdict, Counter
from common.paths import SILVER, BRONZE, GOLD_DB
from common.costs import store_cost

PRIME = (1 << 61) - 1

class MinHashLSH:
    """MinHash + LSH banding (implementasi sendiri, tanpa Spark)."""
    def __init__(self, num_perm=64, bands=16, seed=7):
        r = random.Random(seed); self.n, self.b = num_perm, bands; self.r = num_perm // bands
        self.a = [r.randrange(1, PRIME) for _ in range(num_perm)]; self.c = [r.randrange(PRIME) for _ in range(num_perm)]
    def signature(self, sh):
        hs = [zlib.crc32(x.encode()) for x in sh]
        return [min((a * h + c) % PRIME for h in hs) for a, c in zip(self.a, self.c)]
    def keys(self, sig): return [(i, tuple(sig[i*self.r:(i+1)*self.r])) for i in range(self.b)]

def shingles(title):
    s = set()
    for w in title.split():
        s.add("w:" + w); p = f"#{w}#"; s.update("c:" + p[i:i+3] for i in range(len(p) - 2))
    return s

def tok_eq(a, b):
    return a == b or (len(a) >= 5 and len(b) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85)

def same_model(ta, tb):
    """Aturan keras: token ber-angka (seri/nomor model) harus identik; tiap kata harus punya padanan (toleran typo)."""
    da = {t for t in ta if any(c.isdigit() for c in t)}; db = {t for t in tb if any(c.isdigit() for c in t)}
    return da == db and all(any(tok_eq(x, y) for y in tb) for x in ta) and all(any(tok_eq(y, x) for x in ta) for y in tb)

def match_products(rows):
    lsh = MinHashLSH(); by = {r["listing_id"]: r for r in rows}; sh = {}; buckets = defaultdict(list)
    for r in rows:
        L = r["listing_id"]; sh[L] = shingles(r["clean_title"])
        for k in lsh.keys(lsh.signature(sh[L])): buckets[(r["spec_key"], r["category"]) + k].append(L)  # blok: spesifikasi & kategori sama
    parent = {L: L for L in sh}
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    cand = set()
    for ids in buckets.values():
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)): cand.add((ids[i], ids[j]))
    for a, b in cand:
        u, v = sh[a], sh[b]
        if len(u & v) / len(u | v) >= 0.5 and same_model(by[a]["clean_title"].split(), by[b]["clean_title"].split()):
            parent[find(a)] = find(b)
    g = defaultdict(list)
    for L in sh: g[find(L)].append(L)
    return list(g.values()), len(cand)

def pairs(groups): return {(a, b) for g in groups for a in g for b in g if a < b}
def _rd(fn): return list(csv.DictReader(open(os.path.join(SILVER, fn), encoding="utf-8")))

def next_twin(today):
    for y in (today.year, today.year + 1):
        for m in range(1, 13):
            d = dt.date(y, m, m)
            if d >= today: return d

def ins(db, table, d):
    db.execute(f"INSERT INTO {table}({','.join(d)}) VALUES({','.join('?'*len(d))})", list(d.values()))

SCHEMA = """
CREATE TABLE gold_products(product_id INT PRIMARY KEY, title TEXT, brand TEXT, category TEXT, image TEXT, size_label TEXT, n_offers INT, min_total REAL, max_total REAL);
CREATE TABLE gold_offers(product_id INT, store TEXT, listing_id TEXT, raw_title TEXT, price REAL, strike REAL, claimed_disc REAL, strike_share REAL,
  fake INT, true_disc REAL, subtotal REAL, ship REAL, service REAL, voucher REAL, total REAL, ter REAL, stock INT, rank_total INT, rank_ter INT,
  seller TEXT, seller_type TEXT, ship_from TEXT, product_url TEXT, rating REAL, reviews INT, sold INT);
CREATE TABLE gold_stores(store TEXT, name TEXT, color TEXT, domain TEXT, logo TEXT, icon TEXT, trust REAL, fake_rate REAL, rating REAL, cancel REAL, volatility REAL,
  oos_rate REAL, ship REAL, free_thr REAL, service REAL, service_pct REAL, v_amt REAL, v_pct REAL, v_cap REAL, v_min REAL, n INT, n_disc INT);
CREATE TABLE gold_timing(product_id INT, store TEXT, current_price REAL, p20 REAL, median REAL, best_hour INT, saving REAL, advice TEXT);
CREATE TABLE gold_history(product_id INT, store TEXT, start_ts TEXT, step_h INT, prices TEXT);
CREATE TABLE gold_meta(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX i_off ON gold_offers(product_id); CREATE INDEX i_tim ON gold_timing(product_id); CREATE INDEX i_his ON gold_history(product_id);"""

def build_gold(to_neon=False):
    rows = _rd("listings.csv"); stores = {r["store"]: r for r in _rd("stores.csv")}
    for s in stores.values():
        for k in ("ship", "free_thr", "service", "service_pct", "v_amt", "v_pct", "v_cap", "v_min", "rating", "cancel"): s[k] = float(s[k])
    hist = defaultdict(list)
    for r in _rd("history.csv"): hist[r["listing_id"]].append((r["ts"], float(r["price"])))
    now_ts = max(h[-1][0] for h in hist.values()); now = dt.datetime.strptime(now_ts, "%Y-%m-%d %H:%M")
    groups, ncand = match_products(rows); groups.sort(key=lambda g: min(g)); pid_of = {}
    for i, g in enumerate(groups, 1):
        for L in g: pid_of[L] = i
    by = {r["listing_id"]: r for r in rows}

    offers = []
    for r in rows:   # diskon palsu: harga coret dianggap nyata bila benar-benar dipakai >=35% waktu
        L = r["listing_id"]; h = [p for _, p in hist[L]]; price = float(r["price"]); strike = float(r["strike_price"]) if r["strike_price"] else 0
        claimed = 1 - price / strike if strike > price else 0; frac = sum(p >= 0.95 * strike for p in h) / len(h) if strike else 1
        offers.append(dict(L=L, pid=pid_of[L], store=r["store"], r=r, price=price, strike=strike, claimed=claimed, frac=frac,
                           fake=int(claimed > 0 and frac < 0.35), true_disc=max(0, 1 - price / statistics.median(h)), stock=int(r["stock"])))
    tstats = {}
    for s, st in stores.items():
        o = [x for x in offers if x["store"] == s]; disc = [x for x in o if x["claimed"] > 0]
        fr = sum(x["fake"] for x in disc) / len(disc) if disc else 0
        vol = statistics.mean(statistics.pstdev(p for _, p in hist[x["L"]]) / statistics.mean(p for _, p in hist[x["L"]]) for x in o)
        oos = sum(x["stock"] == 0 for x in o) / len(o)
        trust = 100 * (0.40 * (1 - fr) + 0.25 * st["rating"] / 5 + 0.20 * (1 - min(st["cancel"] * 5, 1)) + 0.10 * (1 - min(vol * 10, 1)) + 0.05 * (1 - min(oos * 5, 1)))
        tstats[s] = dict(trust=round(trust, 1), fake_rate=fr, vol=vol, oos=oos, n=len(o), n_disc=len(disc))
    for x in offers:   # biaya total + TER (metode orisinal)
        x.update(store_cost(x["price"], stores[x["store"]]))
        x["ter"] = round(x["total"] * (1 + (1 - tstats[x["store"]]["trust"] / 100) * 0.20 + (0.03 if x["fake"] else 0)))
        x["rank_total"] = x["rank_ter"] = 0
    per = defaultdict(list)
    for x in offers: per[x["pid"]].append(x)
    for lst in per.values():
        av = [x for x in lst if x["stock"] > 0]
        for key, rk in (("total", "rank_total"), ("ter", "rank_ter")):
            for i, x in enumerate(sorted(av, key=lambda z: z[key]), 1): x[rk] = i

    os.makedirs(os.path.dirname(GOLD_DB), exist_ok=True)
    if os.path.exists(GOLD_DB): os.remove(GOLD_DB)
    db = sqlite3.connect(GOLD_DB); db.executescript(SCHEMA)
    for i, g in enumerate(groups, 1):
        rs = [by[L] for L in g]; pick = lambda k: Counter(r[k] for r in rs).most_common(1)[0][0]
        titles = [r["display_title"] for r in rs if not r["display_title"].isupper()] or [rs[0]["display_title"]]
        tot = [x["total"] for x in per[i] if x["stock"] > 0] or [0]
        ins(db, "gold_products", dict(product_id=i, title=Counter(titles).most_common(1)[0][0], brand=pick("brand"), category=pick("category"),
            image=pick("image"), size_label=pick("size_label"), n_offers=len(g), min_total=min(tot), max_total=max(tot)))
    for x in offers:
        r = x["r"]
        ins(db, "gold_offers", dict(product_id=x["pid"], store=x["store"], listing_id=x["L"], raw_title=r["raw_title"], price=x["price"], strike=x["strike"],
            claimed_disc=x["claimed"], strike_share=x["frac"], fake=x["fake"], true_disc=x["true_disc"], subtotal=x["subtotal"], ship=x["ship"],
            service=x["service"], voucher=x["voucher"], total=x["total"], ter=x["ter"], stock=x["stock"], rank_total=x["rank_total"], rank_ter=x["rank_ter"],
            seller=r["seller_name"], seller_type=r["seller_type"], ship_from=r["ship_from"], product_url=r["product_url"], rating=float(r["rating"]),
            reviews=int(r["reviews"]), sold=int(r["sold"])))
        h = hist[x["L"]]
        ins(db, "gold_history", dict(product_id=x["pid"], store=x["store"], start_ts=h[0][0], step_h=2, prices=",".join(str(int(p)) for _, p in h)))
    for s, st in stores.items():
        t = tstats[s]
        ins(db, "gold_stores", dict(store=s, name=st["name"], color=st["color"], domain=st["domain"], logo=f"images/marketplace/{s}.svg",
            icon=f"images/marketplace/{s}_icon.svg", trust=t["trust"], fake_rate=t["fake_rate"], rating=st["rating"], cancel=st["cancel"], volatility=t["vol"],
            oos_rate=t["oos"], ship=st["ship"], free_thr=st["free_thr"], service=st["service"], service_pct=st["service_pct"], v_amt=st["v_amt"],
            v_pct=st["v_pct"], v_cap=st["v_cap"], v_min=st["v_min"], n=t["n"], n_disc=t["n_disc"]))
    for x in offers:   # waktu beli
        h = hist[x["L"]]; ps = sorted(p for _, p in h); cur = x["price"]; p20 = ps[int(len(ps) * 0.2)]; med = statistics.median(ps)
        hrs = defaultdict(list)
        for ts, p in h: hrs[int(ts[11:13])].append(p)
        best = min(hrs, key=lambda k: statistics.mean(hrs[k])); saving = 1 - statistics.mean(hrs[best]) / cur
        if cur <= p20 * 1.01: adv = "BELI SEKARANG: harga sudah di kisaran terendah 7 hari"
        elif saving >= 0.03: adv = f"TUNGGU sampai sekitar pukul {best:02d}:00 (± {(best - now.hour) % 24} jam lagi), hemat ± {saving*100:.0f}%"
        else: adv = "BELI SEKARANG: tidak ada pola penurunan harga yang jelas"
        ins(db, "gold_timing", dict(product_id=x["pid"], store=x["store"], current_price=cur, p20=p20, median=med, best_hour=best, saving=round(max(saving, 0), 3), advice=adv))

    meta = {"generated_at": now_ts, "n_listings": len(rows), "n_products": len(groups), "n_candidates": ncand,
            "note": "DATA SIMULASI - bukan data resmi Shopee/Tokopedia/TikTok Shop/Lazada"}
    tm, tf = os.path.join(BRONZE, "truth_matches.csv"), os.path.join(BRONZE, "truth_fake.csv")
    if os.path.exists(tm):
        tg = defaultdict(list)
        for r in csv.DictReader(open(tm)): tg[r["product"]].append(r["listing_id"])
        tp_p, pr_p = pairs(tg.values()), pairs(groups); tp = len(tp_p & pr_p)
        meta["match_precision"] = round(tp / len(pr_p), 4) if pr_p else 1; meta["match_recall"] = round(tp / len(tp_p), 4) if tp_p else 1
        tr = {r["listing_id"]: int(r["is_fake"]) for r in csv.DictReader(open(tf))}; ff = {x["L"]: x["fake"] for x in offers}
        tpf = sum(ff[L] and tr[L] for L in ff); pf = sum(ff.values()); af = sum(tr[L] for L in ff if by[L]["strike_price"])
        meta["fake_precision"] = round(tpf / pf, 4) if pf else 1; meta["fake_recall"] = round(tpf / af, 4) if af else 1
    twin = next_twin(now.date()); meta["next_twin_date"] = twin.strftime("%d.%m.%Y"); meta["days_to_twin"] = (twin - now.date()).days
    db.executemany("INSERT INTO gold_meta VALUES(?,?)", [(k, str(v)) for k, v in meta.items()]); db.commit(); db.close()
    if to_neon:
        meta["neon"] = push_to_postgres(GOLD_DB)
    return meta


# ---------------------------------------------------------------------------
# Opsi: tulis hasil Gold ke PostgreSQL (Neon) lewat UPSERT.  python -m pipeline.run --to-neon
# Tabel app (users, user_prefs, wishlist) TIDAK disentuh; wishlist tanpa foreign key ke gold_products.
# ---------------------------------------------------------------------------
PG_KEYS = {  # primary key tiap tabel Gold di Neon (lihat db/schema.sql)
    "gold_products": ["product_id"], "gold_offers": ["listing_id"], "gold_stores": ["store"],
    "gold_timing": ["product_id", "store"], "gold_history": ["product_id", "store"], "gold_meta": ["key"],
}

def push_to_postgres(sqlite_path=GOLD_DB):
    """UPSERT semua tabel Gold dari gold.db ke Neon dalam SATU transaksi.

    Tiap tabel: COPY ke tabel sementara -> INSERT ... ON CONFLICT DO UPDATE -> hapus baris yang
    sudah tidak ada di Gold terbaru. Kalau gagal, data lama di Neon tetap utuh.
    Return: {tabel: jumlah_baris}.
    """
    import psycopg                                   # impor lambat: pipeline biasa tidak butuh Postgres
    from common.config import require_database_url
    from db.load_gold import apply_schema

    lite = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    counts = {}
    try:
        with psycopg.connect(require_database_url(), prepare_threshold=None, connect_timeout=15) as conn:
            with conn.transaction():
                apply_schema(conn)
                for table, keys in PG_KEYS.items():
                    cols = [r[1] for r in lite.execute(f"PRAGMA table_info({table})")]
                    col_list = ", ".join(cols)
                    conn.execute(f"CREATE TEMP TABLE stage_{table} (LIKE {table} INCLUDING DEFAULTS) ON COMMIT DROP")
                    n = 0
                    with conn.cursor() as cur, cur.copy(f"COPY stage_{table} ({col_list}) FROM STDIN") as cp:
                        for row in lite.execute(f"SELECT {col_list} FROM {table}"):
                            cp.write_row(row); n += 1
                    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c not in keys)
                    conn.execute(f"INSERT INTO {table} ({col_list}) SELECT {col_list} FROM stage_{table} "
                                 f"ON CONFLICT ({', '.join(keys)}) DO UPDATE SET {updates}")
                    same = " AND ".join(f"s.{k} = t.{k}" for k in keys)
                    conn.execute(f"DELETE FROM {table} t WHERE NOT EXISTS (SELECT 1 FROM stage_{table} s WHERE {same})")
                    counts[table] = n
                # Perubahan admin atas parameter toko dipertahankan: hitung ulang setelah data baru masuk.
                from db.overrides import apply_all_overrides
                counts["store_overrides"] = sum(apply_all_overrides(conn).values())
            conn.execute("ANALYZE " + ", ".join(PG_KEYS))
    finally:
        lite.close()
    return counts