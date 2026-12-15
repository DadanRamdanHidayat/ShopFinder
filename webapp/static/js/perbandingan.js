/* =====================================================================
   ShopFinder - perbandingan.js (halaman /bandingkan/<id>)
   Menggambar grafik riwayat harga (gold_history) sebagai SVG tanpa library:
   satu garis per marketplace, legenda yang bisa dimatikan/dinyalakan, dan
   tooltip saat kursor/jari digeser. Tombol wishlist ditangani app.js.
   ===================================================================== */
(function () {
    'use strict';

    const host = document.getElementById('price-history-chart');
    const dataEl = document.getElementById('history-data');
    const legend = document.getElementById('history-legend');
    if (!host || !dataEl) return;

    let series = [];
    try { series = JSON.parse(dataEl.textContent || '[]'); } catch (_) { series = []; }
    series = series.filter((s) => Array.isArray(s.points) && s.points.length > 1);
    if (!series.length) { host.textContent = 'Riwayat harga belum tersedia.'; return; }

    const NS = 'http://www.w3.org/2000/svg';
    const hidden = new Set();
    const ts = (iso) => new Date(iso).getTime();
    const rp = (n) => (window.SF ? window.SF.rupiah(n) : 'Rp ' + Math.round(n).toLocaleString('id-ID'));
    const rpShort = (n) => {
        if (n >= 1e6) return (n / 1e6).toFixed(n >= 1e7 ? 0 : 1).replace('.', ',') + ' jt';
        if (n >= 1e3) return Math.round(n / 1e3) + ' rb';
        return String(Math.round(n));
    };
    const dayFmt = new Intl.DateTimeFormat('id-ID', { day: 'numeric', month: 'short' });
    const dateTimeFmt = new Intl.DateTimeFormat('id-ID', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    const el = (name, attrs = {}, text) => {
        const n = document.createElementNS(NS, name);
        for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
        if (text !== undefined) n.textContent = text;
        return n;
    };

    // ---- Legenda (chip per marketplace, bisa diklik) ----
    function buildLegend() {
        if (!legend) return;
        legend.innerHTML = '';
        series.forEach((s) => {
            const last = s.points[s.points.length - 1][1];
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-outline-variant bg-surface-subtle text-primary font-label text-label-md cursor-pointer transition-opacity';
            btn.setAttribute('aria-pressed', 'true');
            btn.innerHTML = `<span style="display:inline-block;width:10px;height:10px;border-radius:9999px;background:${s.color}"></span><span>${s.label}</span><span class="text-on-surface-variant tabular-nums">${rp(last)}</span>`;
            btn.addEventListener('click', () => {
                if (hidden.has(s.store)) hidden.delete(s.store); else hidden.add(s.store);
                if (hidden.size === series.length) hidden.delete(s.store);   // minimal satu garis tampil
                btn.setAttribute('aria-pressed', String(!hidden.has(s.store)));
                legend.querySelectorAll('button').forEach((b, i) => { b.style.opacity = hidden.has(series[i].store) ? '.4' : '1'; });
                draw();
            });
            legend.appendChild(btn);
        });
    }

    // ---- Gambar grafik ----
    function draw() {
        host.querySelectorAll('svg, .sf-tip').forEach((n) => n.remove());
        const W = Math.max(host.clientWidth, 320);
        const H = W < 520 ? 240 : 300;
        const m = { top: 12, right: 16, bottom: 28, left: W < 520 ? 48 : 60 };
        const iw = W - m.left - m.right;
        const ih = H - m.top - m.bottom;

        const visible = series.filter((s) => !hidden.has(s.store));
        const all = visible.flatMap((s) => s.points);
        const t0 = Math.min(...all.map((p) => ts(p[0])));
        const t1 = Math.max(...all.map((p) => ts(p[0])));
        let lo = Math.min(...all.map((p) => p[1]));
        let hi = Math.max(...all.map((p) => p[1]));
        const pad = (hi - lo) * 0.12 || hi * 0.02 || 1;
        lo = Math.max(0, lo - pad); hi += pad;

        const x = (t) => m.left + ((t - t0) / Math.max(t1 - t0, 1)) * iw;
        const y = (v) => m.top + (1 - (v - lo) / Math.max(hi - lo, 1)) * ih;

        const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: '100%', height: H, role: 'presentation' });
        svg.style.display = 'block';

        // grid + label sumbu Y
        for (let i = 0; i <= 4; i++) {
            const v = lo + ((hi - lo) * i) / 4;
            const yy = y(v);
            svg.appendChild(el('line', { x1: m.left, x2: W - m.right, y1: yy, y2: yy, stroke: '#D8E2FF', 'stroke-width': 1 }));
            svg.appendChild(el('text', { x: m.left - 8, y: yy + 4, 'text-anchor': 'end', 'font-size': 11, fill: '#505F76' }, rpShort(v)));
        }
        // label sumbu X (per hari)
        const day = 86400000;
        const firstDay = new Date(t0); firstDay.setHours(24, 0, 0, 0);
        const step = Math.max(1, Math.round(((t1 - t0) / day) / (W < 520 ? 3 : 7)));
        for (let t = firstDay.getTime(), i = 0; t < t1; t += day, i++) {
            if (i % step) continue;
            const xx = x(t);
            svg.appendChild(el('line', { x1: xx, x2: xx, y1: m.top, y2: m.top + ih, stroke: '#EAF1FF', 'stroke-width': 1 }));
            svg.appendChild(el('text', { x: xx, y: H - 8, 'text-anchor': 'middle', 'font-size': 11, fill: '#505F76' }, dayFmt.format(new Date(t))));
        }
        // garis per toko
        visible.forEach((s) => {
            const d = s.points.map((p, i) => `${i ? 'L' : 'M'}${x(ts(p[0])).toFixed(1)},${y(p[1]).toFixed(1)}`).join(' ');
            svg.appendChild(el('path', { d, fill: 'none', stroke: s.color, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
        });
        // penanda interaksi
        const guide = el('line', { y1: m.top, y2: m.top + ih, stroke: '#8292AA', 'stroke-width': 1, 'stroke-dasharray': '3 3', visibility: 'hidden' });
        svg.appendChild(guide);
        const dots = visible.map((s) => {
            const c = el('circle', { r: 4, fill: '#fff', stroke: s.color, 'stroke-width': 2, visibility: 'hidden' });
            svg.appendChild(c);
            return c;
        });
        host.appendChild(svg);

        const tip = document.createElement('div');
        tip.className = 'sf-tip absolute pointer-events-none hidden bg-surface border border-outline-variant rounded px-3 py-2 shadow-md font-body text-body-sm text-on-surface tabular-nums';
        tip.style.zIndex = '5';
        host.appendChild(tip);

        const nearest = (s, t) => {
            let best = s.points[0], bd = Infinity;
            for (const p of s.points) { const dd = Math.abs(ts(p[0]) - t); if (dd < bd) { bd = dd; best = p; } }
            return best;
        };
        const show = (clientX) => {
            const r = svg.getBoundingClientRect();
            const px = ((clientX - r.left) / r.width) * W;
            const t = t0 + ((Math.min(Math.max(px, m.left), W - m.right) - m.left) / iw) * (t1 - t0);
            const rows = visible.map((s, i) => ({ s, p: nearest(s, t), i }));
            const tx = x(ts(rows[0].p[0]));
            guide.setAttribute('x1', tx); guide.setAttribute('x2', tx); guide.setAttribute('visibility', 'visible');
            rows.forEach(({ p, i }) => { dots[i].setAttribute('cx', x(ts(p[0]))); dots[i].setAttribute('cy', y(p[1])); dots[i].setAttribute('visibility', 'visible'); });
            tip.innerHTML = `<div class="font-label text-label-md text-primary mb-1">${dateTimeFmt.format(new Date(ts(rows[0].p[0])))}</div>` +
                rows.sort((a, b) => a.p[1] - b.p[1]).map(({ s, p }) =>
                    `<div class="flex items-center justify-between gap-gutter-md"><span class="inline-flex items-center gap-1.5"><span style="display:inline-block;width:8px;height:8px;border-radius:9999px;background:${s.color}"></span>${s.label}</span><span>${rp(p[1])}</span></div>`).join('');
            tip.classList.remove('hidden');
            const left = Math.min(Math.max((tx / W) * r.width + 12, 0), r.width - tip.offsetWidth - 4);
            tip.style.left = `${left}px`;
            tip.style.top = '8px';
        };
        const hide = () => {
            guide.setAttribute('visibility', 'hidden');
            dots.forEach((c) => c.setAttribute('visibility', 'hidden'));
            tip.classList.add('hidden');
        };
        svg.addEventListener('mousemove', (e) => show(e.clientX));
        svg.addEventListener('touchmove', (e) => { if (e.touches[0]) show(e.touches[0].clientX); }, { passive: true });
        svg.addEventListener('mouseleave', hide);
        svg.addEventListener('touchend', hide);
    }

    buildLegend();
    draw();
    let lastW = host.clientWidth;
    window.addEventListener('resize', () => {
        if (Math.abs(host.clientWidth - lastW) > 8) { lastW = host.clientWidth; draw(); }
    });
})();
