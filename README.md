# ORGATECH — One Organization, One Platform

Portal informasi, kegiatan, manajemen anggota, pengumuman, dan presensi untuk OSIS atau Karang Taruna.

## Deployment Vercel (branch `vercel-deploy`)

Branch ini menambahkan konfigurasi Vercel Services tanpa menghapus susunan Docker pada repository utama.

- Frontend SvelteKit berada di `frontend/`.
- Backend Flask + Python 3.12 berada di `backend/`.
- Permintaan `/api/*` diarahkan ke backend Flask melalui `vercel.json`.
- Database tetap MySQL eksternal; Vercel tidak menjalankan service database dari Docker Compose.

Ikuti panduan lengkap di [docs/VERCEL_DEPLOYMENT.md](docs/VERCEL_DEPLOYMENT.md). Root Directory Vercel harus tetap `./` dan branch yang dipilih adalah `vercel-deploy`.

> Vercel Services masih berstatus Beta. Siapkan database MySQL eksternal dan Environment Variables sebelum deploy.

## Fitur saat ini

- Halaman publik berisi profil organisasi, pengumuman publik, dan agenda kegiatan.
- Login untuk akun yang dibuat pengurus; tidak ada pendaftaran publik.
- Dashboard anggota untuk melihat kegiatan dan mengirim presensi Hadir/Izin/Sakit.
- Dashboard pengurus untuk membuat kegiatan, menerbitkan pengumuman, dan membuat akun anggota/pengurus.
- Daftar anggota untuk pengurus.
- API rekap presensi CSV.
- Password di-hash, cookie sesi HttpOnly/SameSite, token CSRF, dan pembatasan percobaan login.

## Teknologi dan arsitektur

- Frontend: SvelteKit 2, Svelte 5, TypeScript, Tailwind CSS v4.
- Backend: Flask + Gunicorn.
- Database: MySQL 8.4.
- Deployment Docker lokal: satu container aplikasi dan satu service MySQL.
- Deployment Vercel pada branch ini: dua Vercel Services (frontend statis dan backend Flask) serta MySQL eksternal.

## Build dengan Docker

Untuk pengujian lokal pada root repository:

```bash
docker compose up -d --build
```

Dockerfile di root membangun frontend SvelteKit lalu menyalinnya ke image Flask. Di konfigurasi Docker Compose, MySQL hanya dapat diakses dari jaringan internal.

## Environment variables

Salin nilai dari `.env.example` untuk Docker Compose lokal. Untuk deployment Vercel, gunakan template `backend/.env.vercel.example` sebagai daftar variabel dan simpan nilai sebenarnya di Vercel Project Settings.

Variabel penting:
- `SECRET_KEY`: string acak minimal 32 karakter.
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`: koneksi MySQL.
- `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`: admin awal.
- `COOKIE_SECURE=true` untuk HTTPS.
- `TRUST_PROXY=true` bila berada di belakang reverse proxy.
- `APP_TIMEZONE=Asia/Jakarta`.

Migrasi tabel berada di `backend/migrations/001_init.sql`. Untuk MySQL baru, jalankan `python -m orgatech.migrate` dari direktori `backend/` dengan Environment Variables yang sesuai.

## Database

Skema ada di `backend/migrations/001_init.sql`. Tabel utama: `users`, `activities`, `attendance`, `announcements`, dan `login_attempts`.

## Pengujian setelah deploy

1. Buka `/api/health`; hasil normal berisi status `ok` dan database `connected`.
2. Login menggunakan akun admin.
3. Buat akun anggota melalui tab Kelola.
4. Tambahkan kegiatan dengan waktu mulai dan selesai.
5. Login sebagai anggota, buka Kegiatan & Presensi, lalu uji Hadir/Izin/Sakit.
6. Buat pengumuman dan pastikan tampil pada halaman publik jika opsi publik dipilih.

## Catatan presensi

- Satu catatan per anggota per kegiatan.
- Hadir dibuka 60 menit sebelum kegiatan dan ditutup 120 menit setelah kegiatan selesai secara default.
- Izin/Sakit wajib disertai keterangan.
- Presensi online tidak membuktikan kehadiran fisik. Pengurus tetap perlu melakukan verifikasi jika diperlukan.
