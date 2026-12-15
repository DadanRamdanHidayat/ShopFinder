"""Jalankan pipeline:  python -m pipeline.run            (batch, Mode Analis)
                       python -m pipeline.run --stream   (Mode Server: harga baru tiap interval)
                       python -m pipeline.run --to-neon  (setelah Gold jadi, UPSERT ke PostgreSQL Neon)"""
import argparse, time
from pipeline import generator, silver, gold

def batch(seed=42, fresh=True, to_neon=False):
    if fresh:
        n = generator.generate(seed); print(f"[bronze] {n[0]} produk, {n[1]} listing, {n[2]} baris harga")
    print(f"[silver] {silver.build_silver()} listing bersih")
    m = gold.build_gold(to_neon=to_neon); print("[gold]", m)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--stream", action="store_true")
    ap.add_argument("--interval", type=float, default=5)
    ap.add_argument("--ticks", type=int, default=0, help="0 = tanpa batas")
    ap.add_argument("--to-neon", action="store_true", help="tulis hasil Gold ke PostgreSQL Neon (UPSERT)")
    a = ap.parse_args()
    batch(a.seed, to_neon=a.to_neon)
    if a.stream:
        i = 0
        while a.ticks == 0 or i < a.ticks:
            time.sleep(a.interval); i += 1
            print(f"[stream] tick {i}: +{generator.tick()} harga"); batch(fresh=False, to_neon=a.to_neon)
