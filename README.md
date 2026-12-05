# ORGATECH — One Organization, One Platform

Portal informasi, kegiatan, manajemen anggota, pengumuman, dan presensi untuk OSIS atau Karang Taruna.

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
- Satu container aplikasi: frontend statis dan API Flask dilayani dari port 8000.
- Dokploy/Traefik meneruskan trafik ke container aplikasi; MySQL tetap pada jaringan internal.

## Build dengan Docker

Dockerfile di root repository membangun frontend SvelteKit lalu menyalin hasilnya ke image Flask. Di Dokploy gunakan:
- Build type: **Dockerfile**
- Dockerfile path: `Dockerfile`
- Build context: `.`
- Application port: `8000`

Jangan mengubah build context menjadi subfolder.

## Environment variables

Salin nilai dari `.env.example` ke Environment aplikasi Dokploy, lalu ganti semua nilai contoh:

- `APP_ENV=production`
- `SECRET_KEY`: string acak minimal 32 karakter.
- `DB_HOST`: Internal Host dari service MySQL di Dokploy.
- `DB_PORT=3306`, `DB_NAME=orgatech`, `DB_USER=orgatech`.
- `DB_PASSWORD`: password user database MySQL.
- `ADMIN_EMAIL`, `ADMIN_PASSWORD` (minimal 8 karakter), `ADMIN_NAME`: akun pengurus pertama.
- `COOKIE_SECURE=true` saat situs sudah diakses melalui HTTPS.
- `TRUST_PROXY=true` bila aplikasi berada di belakang satu reverse proxy.
- `APP_TIMEZONE=Asia/Jakarta`.
- `ORG_NAME`, `ORG_DESCRIPTION`, `ORG_CONTACT_EMAIL`, `ORG_ADDRESS`: profil organisasi.

Migrasi tabel dijalankan otomatis sebelum Gunicorn dimulai. Akun admin pertama hanya dibuat jika database belum memiliki admin; deploy berikutnya tidak mengganti password admin yang sudah ada. Simpan password admin dan database dengan aman.

## Database

Skema ada di `backend/migrations/001_init.sql`. Tabel utama: `users`, `activities`, `attendance`, `announcements`, dan `login_attempts`.

## Pengujian setelah deploy

1. Buka `/api/health`; hasil normal berisi status `ok` dan database `connected`.
2. Login menggunakan `ADMIN_EMAIL` dan `ADMIN_PASSWORD`.
3. Buat akun anggota melalui tab Kelola.
4. Tambahkan kegiatan dengan waktu mulai dan selesai.
5. Login sebagai anggota, buka Kegiatan & Presensi, lalu uji Hadir/Izin/Sakit.
6. Buat pengumuman dan pastikan tampil pada halaman publik jika opsi publik dipilih.

## Catatan presensi

- Satu catatan per anggota per kegiatan.
- Hadir dibuka 60 menit sebelum kegiatan dan ditutup 120 menit setelah kegiatan selesai secara default.
- Izin/Sakit wajib disertai keterangan.
- Presensi online tidak membuktikan kehadiran fisik. Pengurus tetap perlu melakukan verifikasi jika diperlukan.
