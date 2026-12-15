"""Foto produk & logo marketplace DUMMY (SVG ilustrasi, bukan foto asli)."""
import os, hashlib
from xml.sax.saxutils import escape
from common.paths import DATA

IMG = os.path.join(DATA, "images")
HUE = {"phone": 215, "laptop": 250, "tablet": 280, "audio": 340, "watch": 170, "keyboard": 25, "shoes": 10,
       "bag": 95, "home": 45, "camera": 190, "powerbank": 130, "ssd": 300, "tv": 230}
COLORS = {"Hitam": "#1f2937", "Putih": "#f3f4f6", "Biru": "#2563eb", "Silver": "#9ca3af"}

def glyph(kind, c, d):
    """Bentuk sederhana per jenis produk (kanvas 400x400)."""
    L = "#e5eefc"
    if kind == "phone":
        return (f'<rect x="140" y="70" width="120" height="250" rx="20" fill="{c}"/><rect x="149" y="82" width="102" height="226" rx="12" fill="{L}"/>'
                f'<circle cx="168" cy="102" r="9" fill="{d}"/><circle cx="190" cy="102" r="9" fill="{d}"/>')
    if kind == "laptop":
        return (f'<rect x="100" y="105" width="200" height="130" rx="8" fill="{c}"/><rect x="110" y="115" width="180" height="110" fill="{L}"/>'
                f'<polygon points="70,245 330,245 312,272 88,272" fill="{d}"/>')
    if kind == "tablet":
        return f'<rect x="105" y="85" width="190" height="240" rx="16" fill="{c}"/><rect x="117" y="97" width="166" height="216" rx="6" fill="{L}"/>'
    if kind == "audio":
        return (f'<path d="M115 225 A85 85 0 0 1 285 225" stroke="{c}" stroke-width="20" fill="none"/>'
                f'<rect x="92" y="205" width="40" height="80" rx="16" fill="{d}"/><rect x="268" y="205" width="40" height="80" rx="16" fill="{d}"/>')
    if kind == "watch":
        return (f'<rect x="170" y="60" width="60" height="280" rx="14" fill="{d}"/><circle cx="200" cy="200" r="64" fill="{c}"/>'
                f'<circle cx="200" cy="200" r="52" fill="{L}"/><path d="M200 200V165M200 200L222 212" stroke="{d}" stroke-width="5"/>')
    if kind == "keyboard":
        keys = "".join(f'<rect x="{82+i*30}" y="{182+r*28}" width="24" height="20" rx="4" fill="{L}"/>' for r in range(3) for i in range(8))
        return f'<rect x="68" y="168" width="264" height="110" rx="12" fill="{c}"/>{keys}'
    if kind == "shoes":
        return (f'<path d="M78 252V196Q130 188 160 168L192 190Q240 200 302 216Q334 222 334 252Z" fill="{c}"/>'
                f'<rect x="72" y="250" width="266" height="24" rx="12" fill="{L}"/><path d="M165 190l20 14M185 198l20 14" stroke="{L}" stroke-width="5"/>')
    if kind == "bag":
        return (f'<path d="M165 125 Q200 70 235 125" stroke="{d}" stroke-width="12" fill="none"/><rect x="118" y="120" width="164" height="190" rx="34" fill="{c}"/>'
                f'<rect x="140" y="222" width="120" height="68" rx="14" fill="{d}"/>')
    if kind == "home":
        return (f'<rect x="115" y="95" width="170" height="200" rx="46" fill="{c}"/><circle cx="200" cy="190" r="48" fill="{L}"/>'
                f'<circle cx="200" cy="190" r="30" fill="{d}"/><rect x="170" y="118" width="60" height="10" rx="5" fill="{d}"/>')
    if kind == "camera":
        return (f'<rect x="85" y="145" width="230" height="140" rx="16" fill="{c}"/><circle cx="200" cy="215" r="52" fill="{d}"/>'
                f'<circle cx="200" cy="215" r="32" fill="{L}"/><rect x="120" y="128" width="50" height="22" rx="6" fill="{d}"/>')
    if kind == "powerbank":
        return (f'<rect x="130" y="90" width="140" height="230" rx="22" fill="{c}"/>'
                + "".join(f'<circle cx="{165+i*23}" cy="130" r="6" fill="{L}"/>' for i in range(3))
                + f'<rect x="175" y="300" width="50" height="10" rx="4" fill="{d}"/>')
    if kind == "ssd":
        return (f'<rect x="95" y="145" width="210" height="120" rx="14" fill="{c}"/><rect x="115" y="165" width="100" height="42" rx="6" fill="{L}"/>'
                f'<rect x="230" y="168" width="52" height="36" rx="6" fill="{d}"/>')
    return (f'<rect x="65" y="105" width="270" height="170" rx="10" fill="{d}"/><rect x="75" y="115" width="250" height="150" fill="{c}"/>'
            f'<rect x="178" y="275" width="44" height="26" fill="{d}"/><rect x="140" y="300" width="120" height="8" rx="4" fill="{d}"/>')

def product_svg(p):
    h = HUE.get(p["kind"], 200); c = COLORS.get(p["spec"]) or f"hsl({h},55%,45%)"; d = "#0f172a" if c != COLORS["Hitam"] else "#475569"
    model = escape((p["brand"] + " " + p["model"])[:30]); spec = escape(p["spec"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="hsl({h},80%,96%)"/><stop offset="1" stop-color="hsl({h},70%,86%)"/></linearGradient></defs>'
            f'<rect width="400" height="400" fill="url(#g)"/><ellipse cx="200" cy="318" rx="110" ry="10" fill="#0002"/>{glyph(p["kind"], c, d)}'
            f'<text x="20" y="34" font-family="Arial,sans-serif" font-size="15" font-weight="700" fill="hsl({h},60%,25%)">{escape(p["cat"]).upper()}</text>'
            f'<text x="200" y="352" text-anchor="middle" font-family="Arial,sans-serif" font-size="17" font-weight="700" fill="#0f172a">{model}</text>'
            f'<text x="200" y="376" text-anchor="middle" font-family="Arial,sans-serif" font-size="14" fill="#475569">{spec} · gambar ilustrasi</text></svg>')

MP = {"shopee": ("Shopee", "#EE4D2D"), "tokopedia": ("Tokopedia", "#03AC0E"), "tiktok": ("TikTok Shop", "#111827"), "lazada": ("Lazada", "#0F146D")}

def write_images(products):
    os.makedirs(os.path.join(IMG, "produk"), exist_ok=True); os.makedirs(os.path.join(IMG, "marketplace"), exist_ok=True)
    for p in products:
        open(os.path.join(IMG, "produk", f"{p['pid']}.svg"), "w", encoding="utf-8").write(product_svg(p))
    for s, (n, col) in MP.items():
        open(os.path.join(IMG, "marketplace", f"{s}.svg"), "w", encoding="utf-8").write(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 48"><rect width="160" height="48" rx="10" fill="{col}"/>'
            f'<text x="80" y="31" text-anchor="middle" font-family="Arial,sans-serif" font-size="20" font-weight="700" fill="#fff">{n}</text></svg>')
        open(os.path.join(IMG, "marketplace", f"{s}_icon.svg"), "w", encoding="utf-8").write(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="{col}"/>'
            f'<text x="32" y="44" text-anchor="middle" font-family="Arial,sans-serif" font-size="34" font-weight="700" fill="#fff">{n[0]}</text></svg>')
