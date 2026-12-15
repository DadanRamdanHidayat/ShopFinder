/* =====================================================================
   ShopFinder - cari.js (halaman /cari)
   Filter, urutan, dan pagination diproses di server (PostgreSQL):
   tiap perubahan memanggil /cari/hasil lalu mengganti isi grid & pagination
   tanpa reload. URL ikut diperbarui sehingga hasil bisa dibagikan/di-refresh.
   ===================================================================== */
(function () {
    'use strict';

    const grid = document.getElementById('product-grid');
    const pager = document.getElementById('pagination');
    const resultCount = document.getElementById('result-count');
    const resultTotal = document.getElementById('result-total');
    const sortSelect = document.getElementById('sort-select');
    const searchForm = document.getElementById('search-page-form');
    const searchInput = document.getElementById('search-page-input');
    if (!grid) return;

    let currentPage = Number(new URLSearchParams(location.search).get('page')) || 1;
    let controller = null;
    let debounceTimer = null;

    // ------------------------------------------------------------------
    // Mobile filter sidebar toggle (dari UI asli)
    // ------------------------------------------------------------------
    const filterToggle = document.getElementById('mobile-filter-toggle');
    const filterSidebar = document.getElementById('filter-sidebar');
    if (filterToggle && filterSidebar) {
        filterToggle.addEventListener('click', () => {
            const isHidden = filterSidebar.classList.contains('hidden');
            filterSidebar.classList.toggle('hidden', !isHidden);
            filterToggle.setAttribute('aria-expanded', String(isHidden));
        });
    }

    // ------------------------------------------------------------------
    // Kumpulkan filter -> query string
    // ------------------------------------------------------------------
    function buildParams(page) {
        const p = new URLSearchParams();
        const q = (searchInput?.value || '').trim();
        if (q) p.set('q', q);
        document.querySelectorAll('input[name="category"]:checked').forEach((el) => p.append('kategori', el.value));
        document.querySelectorAll('input[name="marketplace"]:checked').forEach((el) => p.append('marketplace', el.value));
        const min = Number(document.getElementById('price-min')?.value || 0);
        const max = Number(document.getElementById('price-max')?.value || 0);
        if (min > 0) p.set('min', String(Math.round(min)));
        if (max > 0) p.set('max', String(Math.round(max)));
        const rating = document.querySelector('input[name="rating"]:checked')?.value;
        if (rating && Number(rating) > 0) p.set('rating', rating);
        if (document.getElementById('filter-discount-20')?.checked) p.set('diskon20', '1');
        if (!document.getElementById('filter-stock')?.checked) p.set('stok', '0');
        if (document.getElementById('filter-official')?.checked) p.set('official', '1');
        const sort = sortSelect?.value || 'relevan';
        if (sort !== 'relevan') p.set('sort', sort);
        if (page > 1) p.set('page', String(page));
        return p;
    }

    // ------------------------------------------------------------------
    // Ambil hasil dari server dan pasang ke halaman
    // ------------------------------------------------------------------
    async function load(page = 1, { scroll = false } = {}) {
        currentPage = page;
        const params = buildParams(page);
        const qs = params.toString();
        history.replaceState(null, '', qs ? `/cari?${qs}` : '/cari');

        if (controller) controller.abort();
        controller = new AbortController();
        grid.setAttribute('aria-busy', 'true');
        try {
            const res = await fetch(`/cari/hasil${qs ? `?${qs}` : ''}`, {
                headers: { Accept: 'application/json' },
                credentials: 'same-origin',
                signal: controller.signal,
            });
            const data = await res.json();
            if (!res.ok || data.ok === false) throw new Error(data.error || `Gagal memuat (${res.status})`);

            grid.innerHTML = data.grid_html;
            if (pager) pager.innerHTML = data.pagination_html;
            if (resultCount) resultCount.textContent = String(data.count);
            if (resultTotal) resultTotal.textContent = new Intl.NumberFormat('id-ID').format(data.total);
            currentPage = data.page;
            window.SF?.refreshIcons();
            grid.querySelectorAll('[data-wishlist-id][data-saved="1"]').forEach((b) => window.SF?.paintWishlistButton(b, true));
            if (scroll) grid.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } catch (err) {
            if (err.name === 'AbortError') return;
            window.SF?.toast(err.message || 'Gagal memuat hasil pencarian.', 'error');
        } finally {
            grid.removeAttribute('aria-busy');
        }
    }

    const loadSoon = (delay = 350) => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => load(1), delay);
    };

    // ------------------------------------------------------------------
    // Event
    // ------------------------------------------------------------------
    document.querySelectorAll('.filter-input').forEach((input) => {
        if (input.type === 'number') {
            input.addEventListener('input', () => loadSoon(600));   // tunggu user selesai mengetik
            input.addEventListener('change', () => loadSoon(0));
        } else {
            input.addEventListener('change', () => loadSoon(0));
        }
    });
    sortSelect?.addEventListener('change', () => load(1));

    searchForm?.addEventListener('submit', (e) => {
        e.preventDefault();
        load(1);
    });

    // Search history suggestions click
    document.querySelectorAll('.history-chip').forEach((btn) => {
        btn.addEventListener('click', () => {
            if (!searchInput) return;
            searchInput.value = btn.dataset.historyQuery || btn.textContent.trim();
            searchInput.focus();
            load(1);
        });
    });

    // Pagination (tombol dirender ulang -> event delegation)
    pager?.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-page]');
        if (!btn || btn.disabled) return;
        const page = Number(btn.dataset.page);
        if (page >= 1 && page !== currentPage) load(page, { scroll: true });
    });

    // Reset filter
    function resetFilters() {
        document.querySelectorAll('.filter-input[type="checkbox"]').forEach((cb) => {
            cb.checked = cb.id === 'filter-stock';
        });
        document.querySelectorAll('.filter-input[type="number"]').forEach((inp) => { inp.value = ''; });
        const allRating = document.querySelector('input[name="rating"][value="0"]');
        if (allRating) allRating.checked = true;
        if (searchInput) searchInput.value = '';
        if (sortSelect) sortSelect.value = 'relevan';
        load(1);
    }

    document.getElementById('reset-filters-btn')?.addEventListener('click', resetFilters);
    document.getElementById('reset-filters-bottom')?.addEventListener('click', resetFilters);
    grid.addEventListener('click', (e) => {
        if (e.target.closest('#reset-filters-empty')) resetFilters();
    });
})();
