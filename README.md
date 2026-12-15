# ShopFinder

Aplikasi rekomendasi belanja online termurah — **UAS Pengantar Big Data (SDT-3331)**.
Membandingkan **total bayar** (harga + ongkir + biaya layanan − voucher) antar marketplace, mendeteksi
diskon palsu, menilai kepercayaan toko, dan memberi saran waktu beli.

> **Semua data produk, harga, dan toko adalah SIMULASI** — bukan data resmi Shopee, Tokopedia, TikTok Shop, atau Lazada.
> Keterangan ini juga tampil di footer dan halaman Perbandingan.

## Teknologi

| Lapisan | Pilihan |
|---|---|
| Web | Flask + template Jinja, Tailwind CDN, Lucide icons |
| Database | PostgreSQL di **Neon** (connection string `-pooler`, `sslmode=require`) |
| Pipeline | Bronze → Silver → Gold (Python); hasil Gold disimpan di `data/gold/gold.db` lalu dimuat ke Neon |
| Paket | PyInstaller (opsional, untuk versi portable) |

## Struktur

```
shopfinder/
├── run_app.py                 titik masuk aplikasi
├── common/                    config.py (.env), paths.py, costs.py
├── db/                        schema.sql, indexes.sql, load_gold.py, seed_demo_user.py
├── pipeline/                  generator, silver, gold (+ UPSERT ke Neon), images, run
├── data/                      bronze/, silver/, gold/gold.db, images/
└── webapp/
    ├── app.py  db.py  auth.py
    ├── routes/     home, cari, bandingkan, rekomendasi, wishlist, profil, media
    ├── services/   categories, search, compare, recommend, wishlist, profile
    ├── templates/  base, home, cariproduk, perbandingan, rekomendasi, wishlist, profil, error, components/
    └── static/     css/style.css, js/*.js, foto/
```

## Menjalankan (pertama kali)

Prasyarat: Python 3.10+ dan akun Neon (gratis).

**1. Siapkan Neon.** Buat project di <https://neon.tech>, lalu salin *Pooled connection string*
(host berisi `-pooler`).

**2. Pasang dependensi & isi `.env`.**

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Isi `DATABASE_URL` dan `SECRET_KEY` di `.env` (cara membuat kunci ada di dalam file contoh).

**3. Muat data Gold ke Neon, buat user demo, jalankan.**

```bash
python -m db.load_gold          # buat tabel + index, salin gold.db ke Neon (satu transaksi)
python -m db.seed_demo_user     # (opsional) akun contoh + preferensi + 4 contoh wishlist
python run_app.py               # buka http://127.0.0.1:5000
```

`run_app.py` memeriksa koneksi dan data lebih dulu, dan memberi pesan jelas bila ada yang kurang.

## Halaman

| Alamat | Isi |
|---|---|
| `/` | Home: deal teratas, rekomendasi, produk tren, hitung mundur ke tanggal kembar (`gold_meta.next_twin_date`) |
| `/cari` | Pencarian + filter (kategori, harga, marketplace, rating, diskon ≥ 20%, stok, official), urutan, pagination |
| `/bandingkan/<id>` | Offer per toko, total bayar, TER, grafik riwayat harga 7 hari, saran waktu beli |
| `/rekomendasi` | Rekomendasi berdasarkan kategori, budget, rating, marketplace, dan prioritas |
| `/wishlist` | Produk favorit dengan status Harga Turun / Stabil / Naik; hapus tanpa reload |
| `/profil` | **Tamu:** form Masuk / Daftar. **Sudah login:** data akun (kata sandi di-hash), preferensi belanja, notifikasi |
| `/admin` | **Khusus admin.** Ringkasan: jumlah tamu, user, produk, grafik pendaftaran, wishlist teratas |
| `/admin/user` | Cari user, nonaktifkan/aktifkan, hapus, reset sandi |
| `/admin/pipeline` | Statistik data Gold + tombol jalankan ulang pipeline (status & log langsung) |
| `/admin/toko` | Ubah trust, ongkir, biaya layanan, voucher per marketplace (total bayar, TER, peringkat dihitung ulang) |
| `/admin/produk` | Sembunyikan / tampilkan produk dari semua halaman pengguna |
| `/healthz` | Cek koneksi database (JSON) |

Akses: tamu (belum login) hanya bisa membuka **Home** dan **Cari Produk**. **Perbandingan, Rekomendasi, Wishlist**
dan Profil butuh akun; tamu yang membukanya dialihkan ke `/profil` lalu kembali ke halaman tujuan setelah masuk/daftar.

Daftar memakai nama, email, kata sandi (min. 8 karakter) dan **soal verifikasi hitung** (mis. `8 + 1`) untuk menyaring
bot (ditambah kolom honeypot dan pembatas percobaan). Email tidak diverifikasi lewat tautan karena tidak ada layanan email.

API: `GET /api/auth/captcha`, `POST /api/auth/daftar`, `POST /api/auth/masuk`, `POST|DELETE /api/wishlist/<id>`,
`GET /api/wishlist`, `POST /api/profil/akun`, `POST /api/profil/preferensi`.
Semua request tulis memakai token CSRF.

## Dashboard admin

Pasang sekali (aman diulang, data lama tidak disentuh), lalu masuk lewat halaman Profil dan buka `/admin`:

```bash
python -m db.admin_setup --email admin@contoh.com --name "Admin ShopFinder"   # minta kata sandi lewat prompt
```

- **Admin hanya dibuat lewat skrip ini**, bukan lewat form Daftar. Akun admin tidak tampil/tak bisa diubah dari dashboard.
- **Penghitung tamu**: tiap browser tamu diberi cookie `sf_guest` (ID acak) dan dicatat sekali di `guest_visitors`.
  Tidak ada IP/user agent/halaman yang disimpan; dashboard hanya menampilkan jumlah (total dan baru hari ini).
  Bot, `/healthz`, dan endpoint API tidak dihitung. Satu angka = satu browser, bukan satu orang.
- **Produk disembunyikan** (`hidden_products`) dan **perubahan toko** (`store_overrides`) disimpan di tabel terpisah
  dan diterapkan ulang otomatis di akhir `pipeline.run --to-neon`, jadi tidak tertimpa data baru.
  Halaman pengguna membaca view `v_products`; halaman admin membaca `gold_products`.
- **Lepas perubahan toko** menghapus override; nilai aslinya kembali setelah pipeline dijalankan ulang.
- Tombol pipeline tidak tersedia di versi portable (PyInstaller).

## Cara menghitung

- **Total bayar** = harga + ongkir + biaya layanan − voucher (logika `common/costs.py`).
- **TER** (Total Efektif Terkoreksi Risiko) = total × (1 + 20% × (1 − trust toko) + 3% bila diskon dicurigai palsu).
- **Diskon asli** = penurunan harga dibanding **median riwayat harga**, bukan harga coret yang diklaim toko.
  Badge diskon dan filter "Diskon ≥ 20%" memakai diskon asli ini.
- **Skor rekomendasi (0–100)** = keunggulan TER dan diskon asli, rating, trust toko (bonus Official Store),
  dan popularitas. Bobotnya berubah menurut prioritas yang dipilih; diskon palsu dikenai penalti 10 poin.
- **Kategori UI** (Elektronik, Handphone, Aksesoris, Rumah, Olahraga) dipetakan dari 13 kategori database di
  `webapp/services/categories.py`.

## Pipeline

```bash
python -m pipeline.run                    # bangun ulang Bronze → Silver → Gold (data/gold/gold.db)
python -m pipeline.run --to-neon          # sekaligus UPSERT hasilnya ke Neon
python -m pipeline.run --stream --to-neon # mode stream: harga baru tiap interval, tiap tick ke Neon
```

`--to-neon` bekerja dalam satu transaksi (gagal di tengah = data lama utuh), memperbarui baris yang ada, dan
menghapus baris yang sudah tidak ada di Gold terbaru. Tabel `users`, `user_prefs`, dan `wishlist` tidak disentuh;
`wishlist` sengaja **tanpa foreign key** ke `gold_products`, jadi membangun ulang Gold tidak merusak wishlist
(produk yang hilang hanya tidak ditampilkan).

## Versi portable (opsional)

```bash
build_windows.bat        # Windows
./build_linux_mac.sh     # Linux / macOS
```

Hasilnya `dist/ShopFinder/`. Salin `.env.example` di folder itu menjadi `.env` dan isi nilainya (file `.env`
milikmu tidak disalin otomatis karena berisi kata sandi database), lalu jalankan `ShopFinder`. Laptop tujuan
butuh internet (Neon, Tailwind CDN, font, ikon).

## Pemecahan masalah

| Gejala | Penyebab / solusi |
|---|---|
| `DATABASE_URL belum diisi` | `.env` belum ada di root project (atau di samping `.exe`). |
| `Tidak bisa terhubung ke database` | Cek internet, kata sandi, dan bahwa URL memakai `?sslmode=require`. Neon yang idle butuh beberapa detik untuk bangun; coba lagi. |
| `Tabel Gold belum ada` / produk kosong | Jalankan `python -m db.load_gold`. |
| `Skema dashboard admin belum dipasang` / error kolom `role` | Jalankan `python -m db.admin_setup --email EMAIL_ADMIN`. |
| Ingin akun contoh untuk demo | `python -m db.seed_demo_user` (email `dadan.ramdan@gmail.com`, sandi dari `DEMO_PASSWORD`, default `ShopFinder2026`). |
| Halaman tampil tanpa gaya/ikon | Tailwind CDN dan ikon butuh internet. |
| Session hilang tiap restart | `SECRET_KEY` belum diisi di `.env`. |

## Keputusan desain

- Satu peran: customer. Tamu hanya Home + Cari; fitur lain butuh akun (daftar/masuk di `/profil`). Sesi memakai
  cookie Flask bertanda tangan; kata sandi disimpan sebagai hash. Logout menghapus sesi.
- Halaman lama (compare, basket, timing, fake, stores, quality, admin) tidak dipakai sebagai halaman;
  logikanya ada di `webapp/services/`.
- UI memakai desain final 6 halaman; data hardcode diganti data dari database.
- Pilihan marketplace "Blibli" di desain Rekomendasi diganti **TikTok Shop** karena data simulasi tidak memuat Blibli.