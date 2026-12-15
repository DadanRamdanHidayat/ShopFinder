/* =====================================================================
   ShopFinder - auth.js (/profil untuk tamu): tab Masuk/Daftar, captcha hitung,
   kirim ke /api/auth/masuk dan /api/auth/daftar, lalu pindah ke ?next.
   Setelah berhasil, halaman dimuat ulang penuh karena sesi (dan token CSRF) berganti.
   ===================================================================== */
(function () {
    'use strict';
    const root = document.getElementById('profil-tamu');
    if (!root) return;
    const $ = (id) => document.getElementById(id);
    const next = root.dataset.next || '/';
    const errBox = $('auth-error');
    const forms = { masuk: $('form-masuk'), daftar: $('form-daftar') };
    const tabs = { masuk: $('tab-masuk'), daftar: $('tab-daftar') };
    const ON = ['bg-secondary', 'text-on-secondary'];
    const OFF = ['text-on-surface-variant', 'hover:bg-surface-subtle'];

    function showError(msg) {
        errBox.textContent = msg || '';
        errBox.classList.toggle('hidden', !msg);
    }

    function setCaptcha(question) {
        $('captcha-question').textContent = question;
        $('daftar-captcha').value = '';
    }
    async function loadCaptcha() {
        try {
            setCaptcha((await window.SF.api('/api/auth/captcha')).question);
        } catch (err) {
            $('captcha-question').textContent = '?';
            showError(err.message);
        }
    }

    function selectTab(name) {
        showError('');
        for (const key of Object.keys(forms)) {
            const on = key === name;
            forms[key].classList.toggle('hidden', !on);
            tabs[key].classList.remove(...(on ? OFF : ON));
            tabs[key].classList.add(...(on ? ON : OFF));
            tabs[key].setAttribute('aria-selected', String(on));
        }
        if (name === 'daftar') loadCaptcha();
        (name === 'daftar' ? $('daftar-nama') : $('masuk-email')).focus({ preventScroll: true });
    }
    Object.entries(tabs).forEach(([key, btn]) => btn.addEventListener('click', () => selectTab(key)));
    root.querySelectorAll('[data-switch]').forEach((b) => b.addEventListener('click', () => selectTab(b.dataset.switch)));
    $('captcha-refresh').addEventListener('click', loadCaptcha);

    async function submit(form, url, payload, onFail) {
        const btn = form.querySelector('button[type="submit"]');
        showError('');
        btn.disabled = true;
        btn.setAttribute('aria-busy', 'true');
        try {
            const data = await fetchJson(url, payload);
            window.location.href = data.next || next;
        } catch (err) {
            showError(err.message);
            if (onFail) onFail(err);
            btn.disabled = false;
            btn.removeAttribute('aria-busy');
        }
    }

    // SF.api membuang body error; di sini soal captcha baru dari server ikut dibaca.
    async function fetchJson(url, body) {
        let res;
        try {
            res = await fetch(url, {
                method: 'POST', credentials: 'same-origin',
                headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRF-Token': window.SF.csrfToken() },
                body: JSON.stringify(body),
            });
        } catch (_) {
            throw new Error('Tidak bisa terhubung ke server. Periksa koneksi Anda.');
        }
        let data = null;
        try { data = await res.json(); } catch (_) { /* bukan JSON */ }
        if (!res.ok || !data || data.ok === false) {
            const err = new Error((data && data.error) || `Permintaan gagal (${res.status}).`);
            err.captcha = data && data.captcha;
            throw err;
        }
        return data;
    }

    forms.masuk.addEventListener('submit', (e) => {
        e.preventDefault();
        submit(forms.masuk, '/api/auth/masuk', {
            email: $('masuk-email').value, password: $('masuk-password').value, next,
        });
    });

    forms.daftar.addEventListener('submit', (e) => {
        e.preventDefault();
        if ($('daftar-password').value.length < 8) { showError('Kata sandi minimal 8 karakter.'); return; }
        submit(forms.daftar, '/api/auth/daftar', {
            full_name: $('daftar-nama').value, email: $('daftar-email').value,
            password: $('daftar-password').value, captcha: $('daftar-captcha').value,
            website: $('daftar-website').value, next,
        }, (err) => { if (err.captcha) setCaptcha(err.captcha); else loadCaptcha(); });
    });

    selectTab(root.dataset.tab === 'daftar' ? 'daftar' : 'masuk');
})();