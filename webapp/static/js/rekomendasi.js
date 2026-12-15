/* =====================================================================
   ShopFinder - rekomendasi.js (halaman /rekomendasi)
   Pilihan prioritas (pill) + submit form -> /rekomendasi/hasil, lalu hasilnya
   menggantikan #rec-results-wrap tanpa reload. URL ikut diperbarui.
   ===================================================================== */
(function () {
    'use strict';

    const form = document.getElementById('pref-form');
    const wrap = document.getElementById('rec-results-wrap');
    const prioInput = document.getElementById('pref-priority');
    if (!form || !wrap) return;

    const pills = document.querySelectorAll('.priority-pill');
    let controller = null;

    // Priority pill toggle (kelas sama dengan UI asli)
    pills.forEach((pill) => {
        pill.addEventListener('click', () => {
            if (prioInput) prioInput.value = pill.dataset.priority || 'Value for Money';
            pills.forEach((p) => {
                const isSelected = p === pill;
                p.setAttribute('aria-checked', String(isSelected));
                p.classList.toggle('bg-secondary', isSelected);
                p.classList.toggle('text-on-secondary', isSelected);
                p.classList.toggle('bg-surface-subtle', !isSelected);
                p.classList.toggle('border', !isSelected);
                p.classList.toggle('border-outline-variant', !isSelected);
                p.classList.toggle('text-on-surface', !isSelected);
            });
        });
    });

    function params() {
        const p = new URLSearchParams();
        p.set('category', document.getElementById('pref-category')?.value || 'all');
        const budget = Math.round(Number(document.getElementById('pref-budget')?.value || 0));
        if (budget > 0) p.set('budget', String(budget));
        p.set('rating', document.getElementById('pref-rating')?.value || '4.5');
        p.set('marketplace', document.getElementById('pref-marketplace')?.value || 'all');
        p.set('priority', prioInput?.value || 'Value for Money');
        return p;
    }

    async function load() {
        const qs = params().toString();
        history.replaceState(null, '', `/rekomendasi?${qs}`);
        if (controller) controller.abort();
        controller = new AbortController();
        wrap.setAttribute('aria-busy', 'true');
        try {
            const res = await fetch(`/rekomendasi/hasil?${qs}`, {
                headers: { Accept: 'application/json' }, credentials: 'same-origin', signal: controller.signal,
            });
            const data = await res.json();
            if (!res.ok || data.ok === false) throw new Error(data.error || `Gagal memuat (${res.status})`);
            wrap.innerHTML = data.html;
            window.SF?.refreshIcons(wrap);
            document.getElementById('rec-results')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } catch (err) {
            if (err.name !== 'AbortError') window.SF?.toast(err.message || 'Gagal memuat rekomendasi.', 'error');
        } finally {
            wrap.removeAttribute('aria-busy');
        }
    }

    form.addEventListener('submit', (e) => {
        e.preventDefault();
        load();
    });
})();
