@echo off
REM Membuat paket portable ShopFinder (tanpa perlu Python di laptop tujuan). Jalankan di Windows.
REM Prasyarat: file .env sudah terisi (untuk menjalankan app dari kode) dan data Gold sudah dimuat ke Neon
REM (python -m db.load_gold). Aplikasi membaca data dari Neon, bukan dari gold.db.
setlocal
python -m pip install -r requirements.txt || goto :error

pyinstaller --noconfirm --clean --onedir --name ShopFinder ^
  --add-data "webapp\templates;webapp\templates" ^
  --add-data "webapp\static;webapp\static" ^
  --hidden-import webapp.routes.media ^
  --hidden-import webapp.routes.home ^
  --hidden-import webapp.routes.cari ^
  --hidden-import webapp.routes.bandingkan ^
  --hidden-import webapp.routes.rekomendasi ^
  --hidden-import webapp.routes.wishlist ^
  --hidden-import webapp.routes.profil ^
  --collect-all psycopg_binary --collect-all psycopg_pool --hidden-import psycopg ^
  run_app.py || goto :error

REM Foto produk & logo marketplace disajikan dari folder data\images di samping .exe
xcopy /E /I /Y data\images dist\ShopFinder\data\images >nul
copy /Y .env.example dist\ShopFinder\.env.example >nul

echo.
echo Selesai. Folder: dist\ShopFinder
echo 1) Salin .env.example menjadi .env di folder itu lalu isi DATABASE_URL dan SECRET_KEY.
echo    (File .env milikmu TIDAK disalin otomatis karena berisi kata sandi database.)
echo 2) Kirim folder dist\ShopFinder (zip) ke laptop lain dan jalankan ShopFinder.exe (perlu internet).
exit /b 0

:error
echo Build gagal.
exit /b 1
