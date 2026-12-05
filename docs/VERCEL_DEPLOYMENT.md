# Deploy Orgatech ke Vercel

Panduan ini khusus branch `vercel-deploy`. Branch `main` tetap untuk deployment Docker/Ubuntu.

## Arsitektur

Vercel Services menjalankan dua service pada satu deployment/domain:

- `frontend/`: SvelteKit + adapter-static, fallback `index.html`, build ke `build/`.
- `backend/`: Flask pada Python 3.12, entrypoint WSGI `wsgi:app`.
- Semua request `/api/*` diteruskan ke Flask dan path lain ke frontend.

Vercel Services berstatus Beta. Pada project settings, set Framework Preset menjadi **Services**. Import branch `vercel-deploy` dan biarkan Root Directory di root repository (`./`).

## Database

Vercel tidak menjalankan MySQL dari Docker Compose. Siapkan MySQL eksternal yang menerima koneksi dari Vercel. Gunakan hostname, port, nama DB, user, dan password dari provider; jangan memakai hostname Docker `db`.

## Environment Variables (wajib sebelum test)

Tambahkan pada Vercel Project Settings → Environment Variables untuk **Production**, dan juga Preview bila ingin mencoba preview deployment:

- `APP_ENV=production`
- `SECRET_KEY`: nilai acak kuat, minimal 32 karakter
- `APP_TIMEZONE=Asia/Jakarta`
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`: koneksi MySQL eksternal
- `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`: admin pertama
- `COOKIE_SECURE=true`
- `TRUST_PROXY=true`
- `SESSION_HOURS=12`
- `ATTENDANCE_OPEN_BEFORE_MIN=60`
- `ATTENDANCE_CLOSE_AFTER_MIN=120`
- `ORG_NAME`, `ORG_DESCRIPTION`, `ORG_CONTACT_EMAIL`, `ORG_ADDRESS`

Gunakan `backend/.env.vercel.example` sebagai daftar variabel. Jangan commit nilai rahasia. `MYSQL_ROOT_PASSWORD` tidak dipakai oleh deployment Vercel.

**Penting:** `backend/orgatech/__init__.py` memvalidasi `SECRET_KEY` saat Flask app dibuat. Jika `APP_ENV=production` (default) dan `SECRET_KEY` kosong atau kurang dari 32 karakter, proses Python gagal saat import dan request ke backend dapat menampilkan `500 FUNCTION_INVOCATION_FAILED`. Masukkan `SECRET_KEY` terlebih dahulu, lalu redeploy.

## Migrasi database satu kali

Setelah environment variables tersedia, tarik environment dari Vercel CLI pada komputer yang memiliki Python 3.12 dan akses ke MySQL:

```bash
vercel link
vercel env pull .env.local
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
set -a
source ../.env.local
set +a
python -m orgatech.migrate
```

Jalankan migrasi satu kali pada database baru, bukan pada setiap request/cold start. Jangan unggah `.env.local` ke Git.

## Pengujian dan diagnosis

1. Buka halaman publik.
2. Buka `/api/health`; respons normal adalah `status: ok` dan `database: connected`.
3. Jika muncul `500 FUNCTION_INVOCATION_FAILED`, periksa Logs di dashboard Vercel. Cari exception pertama untuk request yang gagal. Pastikan `SECRET_KEY` tersedia di environment deployment dan panjangnya minimal 32 karakter.
4. Jika `/api/health` membalas HTTP 503 dengan `database: unavailable`, fungsi Flask sudah berjalan tetapi koneksi MySQL belum berhasil. Periksa DB host, port, user, password, akses jaringan, dan TLS dari provider.
5. Login sebagai admin, buat anggota/kegiatan/pengumuman, lalu uji presensi Hadir/Izin/Sakit.

Runtime Logs berada di Project → Logs. Filter berdasarkan domain deployment dan waktu request. Simpan exception lengkap dan request ID untuk diagnosis.

## Batasan

- MySQL adalah layanan eksternal, bukan container Vercel.
- Vercel Functions dapat mengalami cold start; koneksi database perlu diuji dengan beban aktual.
- Jika provider MySQL memerlukan TLS/CA khusus, konfigurasi koneksi pada `backend/orgatech/db.py` mungkin perlu penyesuaian.
- Deploy ini belum diuji end-to-end pada akun Vercel. Jalankan build dan smoke test sebelum mengalihkan domain produksi.
