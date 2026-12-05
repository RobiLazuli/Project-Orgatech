# ORGATECH — One Organization, One Platform

Portal informasi, manajemen anggota, presensi, dan kegiatan untuk OSIS atau Karang Taruna.
Dikembangkan dari proyek KotaKitaHub.

## Fitur

| Halaman | Akses | Isi |
| --- | --- | --- |
| `/` | Publik | Profil organisasi, pengumuman publik, kegiatan mendatang, tombol masuk |
| `/auth` | Publik | Login (akun dibuat pengurus) |
| `/faq`, `/about` | Publik | Bantuan, asisten chat, profil, kontak darurat, tim pengembang |
| `/admin` | Admin/Pengurus | Statistik anggota, kegiatan, presensi, laporan |
| `/admin/members` | Admin | CRUD anggota, reset password, aktif/nonaktif |
| `/admin/activities` | Admin | CRUD kegiatan, daftar dan koreksi presensi |
| `/admin/attendance` | Admin | Rekap per anggota/kegiatan, unduh CSV |
| `/admin/announcements` | Admin | CRUD pengumuman (publik / khusus anggota) |
| `/dashboard/...` | Anggota & Admin | Presensi, jadwal, kalender, cuaca, riwayat, pengumuman, profil |

## Arsitektur

```
Browser ──HTTPS──> Traefik (Dokploy) ──> container ORGATECH :8000 ──> service MySQL :3306
                                          Flask API (/api) + SPA SvelteKit     (jaringan internal)
```

- Frontend: SvelteKit (Svelte 5), TypeScript, Tailwind CSS v4, lucide-svelte — build statis.
- Backend: Python Flask (`backend/`), disajikan Gunicorn.
- Database: MySQL 8.4, skema di [`backend/migrations/001_init.sql`](backend/migrations/001_init.sql).

## Aturan presensi

- Satu catatan per anggota per kegiatan (`UNIQUE (activity_id, member_id)`).
- Waktu dan identitas anggota ditentukan server, bukan dikirim dari perangkat.
- **Hadir** hanya dalam jendela: 60 menit sebelum mulai s.d. 120 menit setelah selesai (bisa diatur).
- **Izin/Sakit** wajib berketerangan dan boleh dikirim sebelum jendela dibuka.
- Koreksi hanya oleh pengurus, dan tercatat sebagai "oleh pengurus".
- Presensi online **tidak membuktikan kehadiran fisik** (tidak ada GPS/QR). Pengurus perlu memverifikasi bila itu penting.

## Keamanan

Password di-hash (scrypt), cookie sesi `HttpOnly`/`Secure`/`SameSite=Lax`, token CSRF,
pemeriksaan role di setiap endpoint, validasi input, query berparameter, pembatasan percobaan
login, dan semua rahasia lewat environment variables.

## Menjalankan lokal

Dengan Docker:

```bash
cp .env.example .env    # ganti semua nilai "ganti-..." dan set COOKIE_SECURE=false
docker compose up --build
# buka http://localhost:8000
```

Tanpa Docker (perlu MySQL yang sudah berjalan):

```bash
# terminal 1 — backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export APP_ENV=development COOKIE_SECURE=false DB_HOST=127.0.0.1 DB_NAME=orgatech \
  DB_USER=orgatech DB_PASSWORD=... ADMIN_EMAIL=admin@contoh.id ADMIN_PASSWORD=...
python -m orgatech.migrate
flask --app wsgi run --port 8000

# terminal 2 — frontend (http://localhost:5173, /api diteruskan ke :8000)
npm install
npm run dev
```

## Environment variables

| Variabel | Wajib | Bawaan | Keterangan |
| --- | --- | --- | --- |
| `SECRET_KEY` | Ya | – | String acak ≥ 32 karakter |
| `DB_HOST` | Ya | `db` | Hostname internal MySQL |
| `DB_PORT` | | `3306` | Port internal |
| `DB_NAME` / `DB_USER` | | `orgatech` | Nama database dan user |
| `DB_PASSWORD` | Ya | – | Password user database |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Start pertama | – | Admin awal (password ≥ 8) |
| `ADMIN_NAME` | | `Administrator` | Nama admin awal |
| `APP_ENV` | | `production` | `development` melonggarkan syarat `SECRET_KEY` |
| `APP_TIMEZONE` | | `Asia/Jakarta` | Zona waktu jadwal dan presensi |
| `COOKIE_SECURE` | | `true` | `false` hanya untuk uji lokal HTTP |
| `TRUST_PROXY` | | `true` | `true` bila tepat di belakang satu reverse proxy |
| `SESSION_HOURS` | | `12` | Masa berlaku sesi |
| `ATTENDANCE_OPEN_BEFORE_MIN` | | `60` | Presensi dibuka sebelum mulai (menit) |
| `ATTENDANCE_CLOSE_AFTER_MIN` | | `120` | Presensi ditutup setelah selesai (menit) |
| `ORG_NAME`, `ORG_DESCRIPTION`, `ORG_CONTACT_EMAIL`, `ORG_ADDRESS` | | | Profil organisasi |
| `FRONTEND_DIR` | | diatur Docker | Lokasi hasil build frontend |
| `MYSQL_ROOT_PASSWORD` | compose | – | Hanya untuk `docker-compose.yml` |

Lokasi widget cuaca diatur di `src/lib/types/index.ts` (`WEATHER_LOCATION`).

## Ringkasan API

`GET /api/health`, `GET /api/public/overview`, `POST /api/auth/login|logout`, `GET /api/auth/me`,
`PUT /api/auth/password`, `PUT /api/profile`, `/api/members`, `/api/activities`,
`/api/announcements`, `POST /api/activities/{id}/attendance`,
`PUT|DELETE /api/activities/{id}/attendance/{member_id}`, `GET /api/attendance/me`,
`GET /api/reports/...`. Permintaan selain GET memerlukan header `X-CSRF-Token` (kecuali login).

## Perubahan dari KotaKitaHub

- Dipertahankan: SvelteKit, Tailwind, lucide, widget kalender dan cuaca, FAQ, asisten chat,
  halaman Tentang, tim pengembang, nomor darurat, komponen Modal/Spinner/Navbar/Footer.
- Diganti: Supabase → Flask + MySQL; adapter Vercel → adapter statis; login OTP dan mode demo
  dihapus.
- Dihapus karena khusus layanan kota: laporan warga/tiket, usulan kota, peta Leaflet, data contoh.
  Semuanya masih ada di riwayat Git (commit sebelum ORGATECH).

## Dokumentasi lain

- [Deploy lewat Dokploy](docs/DEPLOY_DOKPLOY.md)
- [Pengujian](docs/TESTING.md)

## Kontak

adelardmikaeel10@gmail.com · agustiannurdiansyah02222@gmail.com · robya1529@gmail.com
