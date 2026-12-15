/* =====================================================================
   ShopFinder - profil.js (halaman /profil)
   - Edit Profil: fokus ke form akun
   - Tampilkan/sembunyikan kata sandi (nilai awal hanya DUMMY; password asli tidak pernah
     dikirim ke browser, di server disimpan sebagai hash)
   - Simpan Perubahan -> POST /api/profil/akun
   - Preferensi & notifikasi tersimpan otomatis -> POST /api/profil/preferensi
   ===================================================================== */
(function () {
    'use strict';

    const $ = (id) => document.getElementById(id);

    // Edit profile focus
    $('edit-profile-btn')?.addEventListener('click', () => {
        $('informasi-akun')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        $('full-name')?.focus({ preventScroll: true });
    });

    // ------------------------------------------------------------------
    // Kata sandi: dummy dikosongkan saat fokus, dikembalikan bila tidak diisi
    // ------------------------------------------------------------------
    const pwInput = $('password-field');
    const pwBtn = $('toggle-pw-btn');
    const dummy = pwInput?.dataset.dummy || '';
    if (pwInput && pwBtn) {
        pwBtn.addEventListener('click', () => {
            const isPw = pwInput.type === 'password';
            pwInput.type = isPw ? 'text' : 'password';
            pwBtn.setAttribute('aria-label', isPw ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi');
        });
        pwInput.addEventListener('focus', () => { if (pwInput.value === dummy) pwInput.value = ''; });
        pwInput.addEventListener('blur', () => { if (!pwInput.value) pwInput.value = dummy; });
    }

    // ------------------------------------------------------------------
    // Simpan akun
    // ------------------------------------------------------------------
    const accountForm = $('account-form');
    const feedback = $('save-feedback');
    let feedbackTimer = null;
    const showFeedback = (text, ok = true) => {
        if (!feedback) return;
        feedback.textContent = text;
        feedback.classList.toggle('text-accent-dark', ok);
        feedback.classList.toggle('text-error', !ok);
        feedback.classList.remove('hidden');
        clearTimeout(feedbackTimer);
        feedbackTimer = setTimeout(() => feedback.classList.add('hidden'), 4000);
    };

    accountForm?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const submitBtn = accountForm.querySelector('button[type="submit"]');
        const pw = pwInput?.value ?? '';
        const payload = {
            full_name: $('full-name').value,
            email: $('email-addr').value,
            phone: $('phone-num').value,
        };
        if (pw && pw !== dummy) payload.password = pw;     // dummy tidak pernah dikirim
        submitBtn?.setAttribute('aria-busy', 'true');
        try {
            const data = await window.SF.api('/api/profil/akun', { method: 'POST', body: payload });
            showFeedback('Perubahan akun berhasil disimpan.');
            const u = data.user || {};
            if ($('profile-name') && u.full_name) $('profile-name').textContent = u.full_name;
            if ($('profile-email') && u.email) $('profile-email').textContent = u.email;
            if ($('profile-avatar') && u.full_name) {
                $('profile-avatar').alt = u.full_name;
                $('profile-avatar').src = `https://ui-avatars.com/api/?name=${encodeURIComponent(u.full_name)}&background=0B2D5C&color=fff&bold=true&size=160`;
            }
            if (pwInput) { pwInput.value = dummy; pwInput.type = 'password'; }
        } catch (err) {
            showFeedback(err.message, false);
        } finally {
            submitBtn?.removeAttribute('aria-busy');
        }
    });

    // ------------------------------------------------------------------
    // Preferensi + notifikasi (autosave)
    // ------------------------------------------------------------------
    const CHIP_ON = ['bg-secondary-container', 'text-on-secondary-container', 'border-secondary'];
    const CHIP_OFF = ['bg-surface-subtle', 'text-on-surface', 'border-outline-variant'];
    const CB_ON = ['border-secondary'];
    const CB_OFF = ['border-outline'];

    function paintChip(input) {
        const chip = input.closest('.pref-chip');
        if (!chip) return;
        chip.classList.remove(...(input.checked ? CHIP_OFF : CHIP_ON));
        chip.classList.add(...(input.checked ? CHIP_ON : CHIP_OFF));
        input.classList.remove(...(input.checked ? CB_OFF : CB_ON));
        input.classList.add(...(input.checked ? CB_ON : CB_OFF));
    }

    const checked = (name) => Array.from(document.querySelectorAll(`input[name="${name}"]:checked`)).map((i) => i.value);
    const flag = (name) => !!document.querySelector(`input[name="${name}"]`)?.checked;

    function collectPrefs() {
        return {
            fav_categories: checked('fav_categories'),
            fav_marketplaces: checked('fav_marketplaces'),
            default_budget: Number($('default-budget')?.value || 0),
            min_rating: Number($('pref-min-rating')?.value || 4.5),
            notif_price_drop: flag('notif_price_drop'),
            notif_low_stock: flag('notif_low_stock'),
            notif_recommend: flag('notif_recommend'),
            notif_voucher: flag('notif_voucher'),
        };
    }

    let saveTimer = null;
    let saving = false;
    async function savePrefs() {
        if (saving) { saveTimer = setTimeout(savePrefs, 300); return; }
        saving = true;
        try {
            const data = await window.SF.api('/api/profil/preferensi', { method: 'POST', body: collectPrefs() });
            window.SF.toast('Preferensi tersimpan');
            // Badge lonceng ikut berubah bila notifikasi penurunan harga dimatikan/dinyalakan.
            window.SF.updateNotifBadge(data.notif_count);
        } catch (err) {
            window.SF.toast(err.message, 'error');
        } finally {
            saving = false;
        }
    }

    document.querySelectorAll('.pref-input').forEach((input) => {
        const handler = () => {
            if (input.matches('.pref-chip input')) paintChip(input);
            clearTimeout(saveTimer);
            saveTimer = setTimeout(savePrefs, input.type === 'number' ? 700 : 150);
        };
        input.addEventListener('change', handler);
        if (input.type === 'number') input.addEventListener('input', handler);
    });
})();
