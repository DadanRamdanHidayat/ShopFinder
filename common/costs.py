"""Rumus biaya total, dipakai pipeline (Gold) dan aplikasi (keranjang)."""
def store_cost(subtotal, st):
    g = lambda k: st.get(k) or 0
    ship = 0 if subtotal >= st["free_thr"] else st["ship"]
    service = st["service"] + subtotal * g("service_pct")
    voucher = 0
    if subtotal >= st["v_min"]:
        if g("v_amt"): voucher = st["v_amt"]
        elif g("v_pct"): voucher = min(subtotal * st["v_pct"], g("v_cap") or 1e18)
    ship, service, voucher = round(ship), round(service), round(voucher)
    return {"subtotal": subtotal, "ship": ship, "service": service, "voucher": voucher,
            "total": subtotal + ship + service - voucher}
