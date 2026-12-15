/* =====================================================================
   ShopFinder - admin.js (/admin/*)
   - tombol [data-admin-act]: konfirmasi / prompt -> panggil API -> muat ulang halaman
   - form toko [data-store-form]: simpan & hitung ulang
   - pipeline: jalankan lalu pantau status
   ===================================================================== */
(function () {
    'use strict';
    const $ = (id) => document.getElementById(id);

    function notice(html) {
        const box = $('admin-notice');
        if (!box) return;
        box.innerHTML = html;
        box.classList.remove('hidden');
        box.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

    document.addEventListener('click', async (e) => {
        const b = e.target.closest('[data-admin-act]');
        if (!b || b.disabled) return;
        if (b.dataset.confirm && !window.confirm(b.dataset.confirm)) return;
        let body = b.dataset.body ? JSON.parse(b.dataset.body) : undefined;
        if (b.dataset.prompt) {
            const reason = window.prompt(b.dataset.prompt, '');
            if (reason === null) return;
            body = Object.assign({}, body, { reason });
        }
        b.disabled = true;
        try {
            const data = await window.SF.api(b.dataset.url, { method: b.dataset.method || 'POST', body });
            if (b.dataset.result === 'password' && data.password) {
                notice(`Sandi sementara untuk <strong>${esc(b.dataset.label)}</strong>: <code class="px-1.5 py-0.5 rounded bg-surface font-mono select-all">${esc(data.password)}</code> `
                    + '— salin sekarang, tidak akan ditampilkan lagi. Minta user menggantinya di Profil.');
                b.disabled = false;
            } else {
                window.location.reload();
            }
        } catch (err) {
            window.SF.toast(err.message, 'error');
            b.disabled = false;
        }
    });

    document.querySelectorAll('[data-store-form]').forEach((form) => {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = form.querySelector('button[type="submit"]');
            const payload = {};
            new FormData(form).forEach((v, k) => { payload[k] = v; });
            btn.disabled = true;
            btn.textContent = 'Menghitung ulang…';
            try {
                const data = await window.SF.api(`/api/admin/toko/${encodeURIComponent(form.dataset.storeForm)}`, { method: 'POST', body: payload });
                window.SF.toast(data.offers ? `Tersimpan. ${data.offers} penawaran dihitung ulang.` : 'Tidak ada perubahan.');
                setTimeout(() => window.location.reload(), 700);
            } catch (err) {
                window.SF.toast(err.message, 'error');
                btn.disabled = false;
                btn.textContent = 'Simpan & hitung ulang';
            }
        });
    });

    // ---------------- pipeline ----------------
    const runBtn = $('pipeline-run');
    if (runBtn) {
        const log = $('pipeline-log');
        const badge = $('pipeline-status');
        const LABEL = { idle: 'Siap', running: 'Berjalan…', ok: 'Selesai', error: 'Gagal' };
        let timer = null;

        function paint(s) {
            badge.textContent = LABEL[s.status] || s.status;
            if (s.lines && s.lines.length) {
                log.classList.remove('hidden');
                log.textContent = s.lines.join('\n');
                log.scrollTop = log.scrollHeight;
            }
            runBtn.disabled = s.status === 'running' || !s.available;
        }
        async function poll() {
            try {
                const s = await window.SF.api('/api/admin/pipeline/status');
                paint(s);
                if (s.status === 'running') { timer = setTimeout(poll, 2000); return; }
                if (s.status === 'ok') window.SF.toast('Pipeline selesai. Memuat ulang data…');
                if (s.status === 'ok') setTimeout(() => window.location.reload(), 1500);
                if (s.status === 'error') window.SF.toast('Pipeline gagal. Lihat log di bawah.', 'error');
            } catch (err) {
                timer = setTimeout(poll, 4000);
            }
        }
        runBtn.addEventListener('click', async () => {
            if (!window.confirm(runBtn.dataset.confirm || 'Jalankan pipeline?')) return;
            runBtn.disabled = true;
            try {
                paint(await window.SF.api('/api/admin/pipeline/jalankan', { method: 'POST' }));
                clearTimeout(timer);
                timer = setTimeout(poll, 1500);
            } catch (err) {
                window.SF.toast(err.message, 'error');
                runBtn.disabled = false;
            }
        });
        if ($('pipeline-box').dataset.status === 'running') poll();
    }
})();