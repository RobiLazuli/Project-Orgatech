# Deploy Orgatech ke Vercel

Dokumen ini berlaku untuk branch `vercel-deploy`. Branch `main` tetap dipertahankan untuk deployment Docker/Ubuntu.

## Arsitektur

Vercel Services menjalankan dua service dari satu repository:

- `frontend/`: hasil build statis SvelteKit. Build output adalah folder `build/`.
- `backend/`: aplikasi Flask pada Python 3.12, menggunakan `wsgi.py` sebagai WSGI entrypoint.
- `/api/*`: diarahkan ke Flask. Rute API Flask sudah menggunakan awalan `/api/`, jadi tidak perlu mengubah URL yang dipanggil frontend.

Konfigurasi routing dan build ada di `vercel.json`.

> Vercel Services masih berstatus Beta. Aktifkan/akses fitur Services pada akun Vercel sebelum deploy.

## 1. Import repository

1. Hubungkan GitHub ke Vercel.
2. Import repository `Project-Orgatech`.
3. Pilih branch `vercel-deploy`.
4. Biarkan Root Directory pada root repository (`./`). Jangan mengubahnya menjadi `frontend/` atau `backend/`, karena konfigurasi Services ada pada root.
5. Vercel akan membaca `vercel.json`, membangun kedua service, lalu mengarahkan `/api/*` ke backend dan path lain ke frontend.

## 2. Siapkan MySQL eksternal

Vercel Functions tidak menjalankan service MySQL dari `docker-compose.yml`. Gunakan server MySQL terkelola/eksternal yang dapat diakses melalui jaringan dari Vercel.

Dapatkan hostname, port, nama database, username, dan password dari provider database. Jangan gunakan `DB_HOST=db`; nama host itu hanya berlaku di jaringan Docker Compose lokal.

Pastikan:
- Provider mengizinkan koneksi TCP dari aplikasi Vercel.
- Koneksi TLS/SSL mengikuti petunjuk provider.
- Database dan user aplikasi sudah dibuat.
- Kredensial tidak dimasukkan ke Git.

## 3. Tambahkan Environment Variables di Vercel

Tambahkan variabel berikut pada Project Settings → Environment Variables. Isi nilai rahasia langsung di dashboard, jangan commit ke repository.

| Variable | Nilai/petunjuk |
| --- | --- |
| `APP_ENV` | `production` |
| `SECRET_KEY` | String acak minimal 32 karakter |
| `APP_TIMEZONE` | `Asia/Jakarta` |
| `DB_HOST` | Hostname MySQL eksternal |
| `DB_PORT` | Port MySQL dari provider (umumnya 3306) |
| `DB_NAME` | Nama database yang dibuat |
| `DB_USER` | User database aplikasi |
| `DB_PASSWORD` | Password user database |
| `ADMIN_EMAIL` | Email admin pertama |
| `ADMIN_PASSWORD` | Password admin kuat, minimal 8 karakter |
| `ADMIN_NAME` | Nama admin pertama |
| `COOKIE_SECURE` | `true` |
| `TRUST_PROXY` | `true` |
| `SESSION_HOURS` | `12` |
| `ATTENDANCE_OPEN_BEFORE_MIN` | `60` |
| `ATTENDANCE_CLOSE_AFTER_MIN` | `120` |
| `ORG_NAME` | `Orgatech` |
| `ORG_DESCRIPTION` | Deskripsi portal organisasi |
| `ORG_CONTACT_EMAIL` | Email kontak organisasi |
| `ORG_ADDRESS` | Alamat organisasi |

`MYSQL_ROOT_PASSWORD` tidak diperlukan untuk deployment Vercel karena MySQL tidak dijalankan oleh Compose di Vercel.

## 4. Jalankan migrasi database satu kali

Jangan menjalankan migrasi pada setiap request atau cold start Function. Setelah database dan Environment Variables siap, jalankan migrasi satu kali dari komputer/Ubuntu yang memiliki Python 3.12 dan akses jaringan ke database.

Salah satu cara adalah menghubungkan folder repository ke Vercel CLI, lalu menarik environment variables:

```bash
vercel link
vercel env pull .env.local
```

Kemudian dari root repository:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
set -a
source ../.env.local
set +a
python -m orgatech.migrate
```

Perintah terakhir menjalankan `backend/migrations/001_init.sql` dan membuat admin pertama bila belum ada admin. Jalankan sekali untuk database baru. Jangan pernah mengunggah `.env.local` atau kredensialnya ke GitHub.

## 5. Uji deployment

Setelah deploy:

1. Buka URL Vercel dan pastikan halaman publik Orgatech tampil.
2. Buka `/api/health`; hasil normal berisi `status: ok` dan `database: connected`.
3. Login menggunakan akun admin yang dimasukkan pada Environment Variables.
4. Buat akun anggota, kegiatan, dan pengumuman.
5. Login sebagai anggota dan uji presensi Hadir/Izin/Sakit.
6. Pastikan data tetap tersimpan setelah halaman dimuat ulang.

## Catatan dan batasan

- Vercel Services membangun frontend dan backend secara terpisah, tetapi keduanya berbagi satu deployment/domain.
- MySQL tetap layanan eksternal. Vercel tidak membaca service `db` pada `docker-compose.yml`.
- Migrasi database dilakukan manual satu kali sebelum penggunaan.
- `COOKIE_SECURE=true` diperlukan untuk cookie session pada HTTPS.
- Simpan `SECRET_KEY`, password database, dan password admin hanya di Environment Variables.
- Bila provider MySQL mensyaratkan sertifikat CA khusus, ikuti konfigurasi TLS dari provider; koneksi database pada kode saat ini perlu disesuaikan dengan persyaratan tersebut.
