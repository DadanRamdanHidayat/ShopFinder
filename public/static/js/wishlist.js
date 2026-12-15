/* =====================================================================
   ShopFinder - wishlist.js (halaman /wishlist)
   Hapus produk lewat API (DELETE /api/wishlist/<id>) lalu hitung ulang jumlah,
   badge notifikasi, dan state kosong TANPA reload. Filter/urutan berjalan di browser
   (data-price, data-rating, data-order pada tiap kartu).
   ===================================================================== */
(function () {
    'use strict';

    const grid = document.getElementById('wishlist-grid');
    const emptyState = document.getElementById('empty-wishlist-state');
    const countEl = document.getElementById('wishlist-count');
    const toggleEmptyBtn = document.getElementById('toggle-empty-preview');
    if (!grid) return;

    let forceEmptyPreview = false;   // pratinjau state kosong (tombol 'Lihat State Kosong' dari UI)

    function updateWishlistState() {
        const visibleCards = document.querySelectorAll('.wl-card:not(.removed)');
        if (countEl) countEl.textContent = forceEmptyPreview ? '0' : String(visibleCards.length);
        const showEmpty = forceEmptyPreview || visibleCards.length === 0;
        grid.classList.toggle('hidden', showEmpty);
        emptyState?.classList.toggle('hidden', !showEmpty);
    }

    // Hapus produk: server dulu, baru kartu disembunyikan
    document.querySelectorAll('.remove-wl-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
            const card = btn.closest('.wl-card');
            const id = btn.dataset.productId || card?.dataset.productId;
            if (!card || !id) return;
            btn.setAttribute('aria-busy', 'true');
            try {
                const data = await window.SF.api(`/api/wishlist/${encodeURIComponent(id)}`, { method: 'DELETE' });
                card.classList.add('removed', 'hidden');
                window.SF.updateNotifBadge(data.notif_count);
                if (countEl && !forceEmptyPreview) countEl.textContent = String(data.count);
                updateWishlistState();
                window.SF.toast('Dihapus dari wishlist');
            } catch (err) {
                window.SF.toast(err.message, 'error');
            } finally {
                btn.removeAttribute('aria-busy');
            }
        });
    });

    toggleEmptyBtn?.addEventListener('click', () => {
        forceEmptyPreview = !forceEmptyPreview;
        toggleEmptyBtn.textContent = forceEmptyPreview ? 'Tampilkan Produk' : 'Lihat State Kosong';
        updateWishlistState();
    });

    // Filter / Sort pills
    const filterBtns = document.querySelectorAll('.wl-filter');
    filterBtns.forEach((btn) => {
        btn.addEventListener('click', () => {
            filterBtns.forEach((b) => {
                const active = b === btn;
                b.setAttribute('aria-selected', String(active));
                b.classList.toggle('bg-secondary', active);
                b.classList.toggle('text-on-secondary', active);
                b.classList.toggle('bg-surface', !active);
                b.classList.toggle('border', !active);
                b.classList.toggle('border-outline-variant', !active);
                b.classList.toggle('text-on-surface', !active);
            });
            const mode = btn.dataset.sort;
            const allCards = Array.from(document.querySelectorAll('.wl-card'));
            allCards.sort((a, b) => {
                if (mode === 'lowest') return Number(a.dataset.price) - Number(b.dataset.price);
                if (mode === 'rating') return Number(b.dataset.rating) - Number(a.dataset.rating);
                if (mode === 'recent') return Number(b.dataset.order) - Number(a.dataset.order);
                return Number(a.dataset.order) - Number(b.dataset.order);
            });
            allCards.forEach((c) => grid.appendChild(c));
        });
    });

    updateWishlistState();
})();
