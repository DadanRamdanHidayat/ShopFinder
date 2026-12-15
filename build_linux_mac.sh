#!/bin/sh
# Membuat paket portable ShopFinder (Linux/macOS).
# Prasyarat: data Gold sudah dimuat ke Neon (python3 -m db.load_gold). App membaca data dari Neon.
set -e
python3 -m pip install -r requirements.txt

pyinstaller --noconfirm --clean --onedir --name ShopFinder \
  --add-data "webapp/templates:webapp/templates" \
  --add-data "webapp/static:webapp/static" \
  --hidden-import webapp.routes.media \
  --hidden-import webapp.routes.home \
  --hidden-import webapp.routes.cari \
  --hidden-import webapp.routes.bandingkan \
  --hidden-import webapp.routes.rekomendasi \
  --hidden-import webapp.routes.wishlist \
  --hidden-import webapp.routes.profil \
  --collect-all psycopg_binary --collect-all psycopg_pool --hidden-import psycopg \
  run_app.py

# Foto produk & logo marketplace disajikan dari folder data/images di samping executable
mkdir -p dist/ShopFinder/data
cp -r data/images dist/ShopFinder/data/images
cp .env.example dist/ShopFinder/.env.example

echo
echo "Selesai. Folder: dist/ShopFinder"
echo "1) Salin .env.example menjadi .env di folder itu lalu isi DATABASE_URL dan SECRET_KEY."
echo "   (File .env milikmu TIDAK disalin otomatis karena berisi kata sandi database.)"
echo "2) Kirim folder dist/ShopFinder ke laptop lain dan jalankan ./ShopFinder (perlu internet)."
