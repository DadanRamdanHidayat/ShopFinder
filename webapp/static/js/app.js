/* =====================================================================
   ShopFinder - app.js (dimuat di semua halaman lewat base.html)
   - Navbar: transparan di atas, garis/blur saat di-scroll (dari UI asli)
   - Menu mobile (dari UI asli)
   - window.SF: helper bersama (fetch JSON + CSRF, toast, format Rupiah,
     toggle wishlist) yang dipakai js per halaman.
   ===================================================================== */
(function () {
    'use strict';

    // ------------------------------------------------------------------
    // Navbar: tanpa garis saat di posisi paling atas, garis muncul saat halaman di-scroll.
    // Home memakai class 'nav-hidden' (navbar fixed di atas banner); halaman lain tidak.
    // ------------------------------------------------------------------
    const siteNavbar = document.getElementById('site-navbar');
    const hideOnTop = !!siteNavbar && siteNavbar.classList.contains('nav-hidden');

    const updateNavbarOnScroll = () => {
        if (!siteNavbar) return;
        const isScrolled = window.scrollY > 10;

        if (hideOnTop) siteNavbar.classList.toggle('nav-hidden', !isScrolled);
        siteNavbar.classList.toggle('bg-transparent', !isScrolled);
        siteNavbar.classList.toggle('border-transparent', !isScrolled);
        siteNavbar.classList.toggle('shadow-none', !isScrolled);

        siteNavbar.classList.toggle('bg-white/85', isScrolled);
        siteNavbar.classList.toggle('backdrop-blur-xl', isScrolled);
        siteNavbar.classList.toggle('border-outline-variant', isScrolled);
        siteNavbar.classList.toggle('shadow-sm', isScrolled);
    };

    window.addEventListener('scroll', updateNavbarOnScroll, { passive: true });
    updateNavbarOnScroll();

    // Mobile menu toggle
    const mobileBtn = document.getElementById('mobile-menu-btn');
    const mobileNav = document.getElementById('mobile-nav');
    if (mobileBtn && mobileNav) {
        mobileBtn.addEventListener('click', () => {
            const isHidden = mobileNav.classList.contains('hidden');
            mobileNav.classList.toggle('hidden', !isHidden);
            mobileNav.classList.toggle('flex', isHidden);
            mobileBtn.setAttribute('aria-expanded', String(isHidden));
        });
    }

    // Tombol yang berfungsi sebagai tautan (desain UI memakai <button>):
    // <button data-href="/bandingkan/12">. Ctrl/Cmd/klik tengah membuka tab baru.
    const notifBtn = document.getElementById('notif-btn');
    const openHref = (e) => {
        const btn = e.target.closest('button[data-href]');
        if (!btn || btn.disabled) return;
        if (e.type === 'auxclick' && e.button !== 1) return;
        e.preventDefault();
        if (e.ctrlKey || e.metaKey || e.type === 'auxclick') window.open(btn.dataset.href, '_blank', 'noopener');
        else window.location.href = btn.dataset.href;
    };
    document.addEventListener('click', openHref);
    document.addEventListener('auxclick', openHref);

    // ------------------------------------------------------------------
    // Helper bersama
    // ------------------------------------------------------------------
    const csrfToken = () => document.querySelector('meta[name="csrf-token"]')?.content || '';

    const rupiahFmt = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 });

    /** 1234567 -> 'Rp 1.234.567' (sama dengan filter Jinja |rupiah). */
    function rupiah(value) {
        const n = Number(value);
        if (!Number.isFinite(n)) return '-';
        return (n < 0 ? '-' : '') + 'Rp ' + rupiahFmt.format(Math.round(Math.abs(n)));
    }

    let toastTimer = null;
    /** Pesan singkat di bawah layar. type: 'ok' | 'error'. */
    function toast(message, type = 'ok') {
        const el = document.getElementById('sf-toast');
        if (!el) return;
        el.textContent = message;
        el.classList.toggle('error', type === 'error');
        el.classList.add('show');
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
    }

    /**
     * fetch JSON dengan header CSRF. Melempar Error berisi pesan server bila gagal.
     * SF.api('/api/wishlist/12', { method: 'POST', body: {...} })
     */
    async function api(url, { method = 'GET', body, headers = {} } = {}) {
        const opts = {
            method,
            headers: { Accept: 'application/json', 'X-CSRF-Token': csrfToken(), ...headers },
            credentials: 'same-origin',
        };
        if (body !== undefined) {
            opts.headers['Content-Type'] = 'application/json';
            opts.body = JSON.stringify(body);
        }
        let res;
        try {
            res = await fetch(url, opts);
        } catch (err) {
            throw new Error('Tidak bisa terhubung ke server. Periksa koneksi Anda.');
        }
        let data = null;
        try { data = await res.json(); } catch (_) { /* respons bukan JSON */ }
        if (res.status === 401 && data && data.login_url) {
            window.location.href = data.login_url;
        }
        if (!res.ok || (data && data.ok === false)) {
            throw new Error((data && data.error) || `Permintaan gagal (${res.status}).`);
        }
        return data || {};
    }

    /** Render ulang ikon lucide setelah HTML baru disisipkan. */
    function refreshIcons(root) {
        if (window.lucide && typeof window.lucide.createIcons === 'function') {
            window.lucide.createIcons(root ? { root } : undefined);
        }
    }

    // ------------------------------------------------------------------
    // Wishlist: tombol apa pun dengan [data-wishlist-id]
    //   POST /api/wishlist/<id>  -> { ok, saved, count, notif_count }
    // Tampilan tombol mengikuti UI asli: text-error + ikon terisi = tersimpan.
    // Event 'sf:wishlist' dikirim ke document agar halaman bisa menghitung ulang.
    // ------------------------------------------------------------------
    function paintWishlistButton(btn, saved) {
        btn.dataset.saved = saved ? '1' : '0';
        btn.setAttribute('aria-pressed', String(saved));
        btn.classList.toggle('text-error', saved);
        if (btn.dataset.wishlistIdle !== 'keep') btn.classList.toggle('text-on-surface-variant', !saved);
        const icon = btn.querySelector('svg');
        if (icon) icon.style.fill = saved ? 'currentColor' : 'none';
        const label = btn.querySelector('[data-wishlist-label]');
        if (label) label.textContent = saved ? (label.dataset.on || 'Tersimpan di Wishlist') : (label.dataset.off || 'Tambah ke Wishlist');
    }

    function updateNotifBadge(count) {
        const badge = document.getElementById('notif-badge');
        if (!badge || count === undefined || count === null) return;
        const n = Number(count) || 0;
        const num = badge.querySelector('span');
        if (num) num.textContent = String(n);
        badge.classList.toggle('hidden', n === 0);
        badge.classList.toggle('inline-flex', n > 0);
        notifBtn?.setAttribute('aria-label', `Notifikasi (${n} belum dibaca)`);
    }

    async function toggleWishlist(productId, btn) {
        if (btn) btn.setAttribute('aria-busy', 'true');
        try {
            const data = await api(`/api/wishlist/${encodeURIComponent(productId)}`, { method: 'POST', body: { action: 'toggle' } });
            document.querySelectorAll(`[data-wishlist-id="${CSS.escape(String(productId))}"]`)
                .forEach((b) => paintWishlistButton(b, !!data.saved));
            updateNotifBadge(data.notif_count);
            toast(data.saved ? 'Ditambahkan ke wishlist' : 'Dihapus dari wishlist');
            document.dispatchEvent(new CustomEvent('sf:wishlist', { detail: { productId: String(productId), ...data } }));
            return data;
        } catch (err) {
            toast(err.message, 'error');
            throw err;
        } finally {
            if (btn) btn.removeAttribute('aria-busy');
        }
    }

    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-wishlist-id]');
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();
        if (document.querySelector('meta[name="sf-auth"]')?.content !== '1') {
            toast('Masuk atau buat akun dulu untuk memakai Wishlist', 'error');
            const next = encodeURIComponent(window.location.pathname + window.location.search);
            setTimeout(() => { window.location.href = '/profil?next=' + next; }, 900);
            return;
        }
        toggleWishlist(btn.dataset.wishlistId, btn).catch(() => {});
    });

    // Samakan tampilan awal tombol wishlist setelah lucide mengganti <i> menjadi <svg>.
    document.addEventListener('DOMContentLoaded', () => {
        setTimeout(() => {
            document.querySelectorAll('[data-wishlist-id][data-saved="1"]').forEach((b) => paintWishlistButton(b, true));
        }, 0);
    });

    window.SF = { api, toast, rupiah, refreshIcons, toggleWishlist, paintWishlistButton, updateNotifBadge, csrfToken };
})();