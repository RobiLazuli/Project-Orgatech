import csv
import hmac
import io
import os
import secrets
from datetime import datetime, timedelta
from functools import wraps
from zoneinfo import ZoneInfo

from flask import Flask, abort, g, jsonify, make_response, request, send_from_directory, session
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

from .db import close_db, execute, fetch_all, fetch_one, get_db


def _bool(name, default=False):
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in ("1", "true", "yes", "on")


def _now():
    return datetime.now(ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Jakarta"))).replace(tzinfo=None)


def _dt(value):
    if not value:
        raise ValueError("Tanggal dan waktu wajib diisi.")
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo:
        parsed = parsed.astimezone(ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Jakarta"))).replace(tzinfo=None)
    return parsed


def _json_row(row):
    if not row:
        return row
    result = {}
    for key, value in row.items():
        result[key] = value.isoformat(sep=" ", timespec="seconds") if isinstance(value, datetime) else value
    return result


def _json_rows(rows):
    return [_json_row(row) for row in rows]


def _body():
    return request.get_json(silent=True) or {}


def _error(message, status=400):
    return jsonify({"error": message}), status


def _current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return fetch_one(
        "SELECT id, name, email, role, is_active, created_at FROM users WHERE id=%s AND is_active=1",
        (user_id,)
    )


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        user = _current_user()
        if not user:
            return _error("Silakan masuk terlebih dahulu.", 401)
        return fn(user, *args, **kwargs)
    return wrapped


def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        user = _current_user()
        if not user:
            return _error("Silakan masuk terlebih dahulu.", 401)
        if user["role"] != "admin":
            return _error("Akses hanya untuk pengurus.", 403)
        return fn(user, *args, **kwargs)
    return wrapped


def create_app():
    app = Flask(__name__, static_folder=None)
    secret = os.getenv("SECRET_KEY", "")
    if os.getenv("APP_ENV", "production") == "production" and len(secret) < 32:
        raise RuntimeError("SECRET_KEY wajib berisi minimal 32 karakter untuk production.")

    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_NAME="orgatech_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=_bool("COOKIE_SECURE", True),
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=int(os.getenv("SESSION_HOURS", "12"))),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )
    if _bool("TRUST_PROXY", True):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.teardown_appcontext(close_db)

    @app.before_request
    def verify_csrf():
        if not request.path.startswith("/api/"):
            return None
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        if request.path == "/api/auth/login":
            return None
        expected = session.get("csrf_token", "")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not expected or not supplied or not hmac.compare_digest(expected, supplied):
            return _error("Token keamanan tidak valid. Muat ulang halaman dan coba lagi.", 403)
        return None

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response

    @app.errorhandler(Exception)
    def handle_exception(error):
        if isinstance(error, HTTPException):
            if request.path.startswith("/api/"):
                return _error(error.description, error.code)
            return error
        app.logger.exception("Unhandled application error")
        if request.path.startswith("/api/"):
            return _error("Terjadi kesalahan internal. Periksa log aplikasi.", 500)
        return "Terjadi kesalahan internal.", 500

    @app.get("/api/health")
    def health():
        try:
            row = fetch_one("SELECT 1 AS ok")
            return jsonify({"status": "ok", "database": "connected" if row and row["ok"] == 1 else "unknown"})
        except Exception:
            app.logger.exception("Database health check failed")
            return jsonify({"status": "error", "database": "unavailable"}), 503

    @app.get("/api/auth/csrf")
    def csrf_token():
        if not session.get("csrf_token"):
            session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify({"csrf_token": session["csrf_token"]})

    @app.post("/api/auth/login")
    def auth_login():
        data = _body()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if not email or not password:
            return _error("Email dan kata sandi wajib diisi.")
        ip = request.remote_addr or "unknown"
        attempts = fetch_one(
            "SELECT COUNT(*) AS total FROM login_attempts WHERE ip_address=%s AND attempted_at > (NOW() - INTERVAL 15 MINUTE)",
            (ip,)
        )
        if attempts and attempts["total"] >= 10:
            return _error("Terlalu banyak percobaan. Coba lagi dalam 15 menit.", 429)
        user = fetch_one("SELECT id, name, email, password_hash, role, is_active FROM users WHERE email=%s", (email,))
        if not user or not user["is_active"] or not check_password_hash(user["password_hash"], password):
            execute("INSERT INTO login_attempts (ip_address) VALUES (%s)", (ip,))
            return _error("Email atau kata sandi tidak sesuai.", 401)
        execute("DELETE FROM login_attempts WHERE ip_address=%s", (ip,))
        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify({
            "message": "Login berhasil.",
            "csrf_token": session["csrf_token"],
            "user": {"id": user["id"], "name": user["name"], "email": user["email"], "role": user["role"]}
        })

    @app.get("/api/auth/me")
    @login_required
    def auth_me(user):
        return jsonify({"user": _json_row(user)})

    @app.post("/api/auth/logout")
    @login_required
    def auth_logout(user):
        session.clear()
        return jsonify({"message": "Logout berhasil."})

    @app.put("/api/auth/password")
    @login_required
    def auth_password(user):
        data = _body()
        current = str(data.get("current_password", ""))
        new = str(data.get("new_password", ""))
        row = fetch_one("SELECT password_hash FROM users WHERE id=%s", (user["id"],))
        if not row or not check_password_hash(row["password_hash"], current):
            return _error("Kata sandi saat ini tidak benar.", 400)
        if len(new) < 8:
            return _error("Kata sandi baru minimal 8 karakter.")
        execute("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(new, method="scrypt"), user["id"]))
        return jsonify({"message": "Kata sandi berhasil diperbarui."})

    @app.get("/api/profile")
    @login_required
    def profile_get(user):
        return jsonify({"profile": _json_row(user)})

    @app.put("/api/profile")
    @login_required
    def profile_update(user):
        data = _body()
        name = str(data.get("name", "")).strip()
        if len(name) < 3:
            return _error("Nama minimal 3 karakter.")
        execute("UPDATE users SET name=%s WHERE id=%s", (name, user["id"]))
        return jsonify({"message": "Profil berhasil diperbarui."})

    @app.get("/api/public/overview")
    def public_overview():
        member_count = fetch_one("SELECT COUNT(*) AS total FROM users WHERE is_active=1")["total"]
        activity_count = fetch_one("SELECT COUNT(*) AS total FROM activities WHERE ends_at >= NOW()")["total"]
        announcements = fetch_all(
            "SELECT id, title, body, created_at FROM announcements WHERE is_public=1 ORDER BY created_at DESC LIMIT 4"
        )
        activities = fetch_all(
            "SELECT id, title, description, location, starts_at, ends_at FROM activities WHERE starts_at >= (NOW() - INTERVAL 1 DAY) ORDER BY starts_at ASC LIMIT 4"
        )
        return jsonify({
            "organization": {
                "name": os.getenv("ORG_NAME", "Orgatech"),
                "description": os.getenv("ORG_DESCRIPTION", "Portal Informasi dan Presensi Organisasi"),
                "contact_email": os.getenv("ORG_CONTACT_EMAIL", ""),
                "address": os.getenv("ORG_ADDRESS", "")
            },
            "stats": {"members": member_count, "activities": activity_count},
            "announcements": _json_rows(announcements),
            "activities": _json_rows(activities)
        })

    @app.get("/api/activities")
    @login_required
    def activities_list(user):
        rows = fetch_all(
            """SELECT a.id, a.title, a.description, a.location, a.starts_at, a.ends_at, a.created_at,
                      mine.status AS my_status, mine.note AS my_note
               FROM activities a
               LEFT JOIN attendance mine ON mine.activity_id=a.id AND mine.member_id=%s
               ORDER BY a.starts_at DESC LIMIT 100""",
            (user["id"],)
        )
        return jsonify({"activities": _json_rows(rows)})

    @app.post("/api/activities")
    @admin_required
    def activities_create(user):
        data = _body()
        title = str(data.get("title", "")).strip()
        if len(title) < 3:
            return _error("Judul kegiatan minimal 3 karakter.")
        try:
            starts = _dt(data.get("starts_at"))
            ends = _dt(data.get("ends_at"))
        except (ValueError, TypeError):
            return _error("Format tanggal kegiatan tidak valid.")
        if ends <= starts:
            return _error("Waktu selesai harus setelah waktu mulai.")
        activity_id = execute(
            "INSERT INTO activities (title, description, location, starts_at, ends_at, created_by) VALUES (%s,%s,%s,%s,%s,%s)",
            (title, str(data.get("description", "")).strip(), str(data.get("location", "")).strip(), starts, ends, user["id"])
        )
        return jsonify({"message": "Kegiatan berhasil dibuat.", "id": activity_id}), 201

    @app.put("/api/activities/<int:activity_id>")
    @admin_required
    def activities_update(user, activity_id):
        data = _body()
        try:
            starts = _dt(data.get("starts_at"))
            ends = _dt(data.get("ends_at"))
        except (ValueError, TypeError):
            return _error("Format tanggal kegiatan tidak valid.")
        if ends <= starts:
            return _error("Waktu selesai harus setelah waktu mulai.")
        changed = execute(
            "UPDATE activities SET title=%s, description=%s, location=%s, starts_at=%s, ends_at=%s WHERE id=%s",
            (str(data.get("title", "")).strip(), str(data.get("description", "")).strip(), str(data.get("location", "")).strip(), starts, ends, activity_id)
        )
        if not changed:
            return _error("Kegiatan tidak ditemukan.", 404)
        return jsonify({"message": "Kegiatan diperbarui."})

    @app.delete("/api/activities/<int:activity_id>")
    @admin_required
    def activities_delete(user, activity_id):
        changed = execute("DELETE FROM activities WHERE id=%s", (activity_id,))
        if not changed:
            return _error("Kegiatan tidak ditemukan.", 404)
        return jsonify({"message": "Kegiatan dihapus."})

    @app.post("/api/activities/<int:activity_id>/attendance")
    @login_required
    def attendance_mark(user, activity_id):
        data = _body()
        status = str(data.get("status", "")).lower()
        note = str(data.get("note", "")).strip()
        if status not in ("present", "excused", "sick"):
            return _error("Status presensi tidak valid.")
        if status in ("excused", "sick") and len(note) < 3:
            return _error("Keterangan izin/sakit wajib diisi.")
        activity = fetch_one("SELECT id, starts_at, ends_at FROM activities WHERE id=%s", (activity_id,))
        if not activity:
            return _error("Kegiatan tidak ditemukan.", 404)
        now = _now()
        open_at = activity["starts_at"] - timedelta(minutes=int(os.getenv("ATTENDANCE_OPEN_BEFORE_MIN", "60")))
        close_at = activity["ends_at"] + timedelta(minutes=int(os.getenv("ATTENDANCE_CLOSE_AFTER_MIN", "120")))
        if status == "present" and not (open_at <= now <= close_at):
            return _error("Presensi hadir belum dibuka atau sudah ditutup.", 403)
        if status in ("excused", "sick") and now > close_at:
            return _error("Periode pengajuan keterangan sudah ditutup.", 403)
        execute(
            """INSERT INTO attendance (activity_id, member_id, status, note, recorded_at)
               VALUES (%s,%s,%s,%s,NOW())
               ON DUPLICATE KEY UPDATE status=VALUES(status), note=VALUES(note), recorded_at=NOW()""",
            (activity_id, user["id"], status, note)
        )
        return jsonify({"message": "Presensi berhasil disimpan.", "status": status})

    @app.put("/api/activities/<int:activity_id>/attendance/<int:member_id>")
    @admin_required
    def attendance_correct(user, activity_id, member_id):
        data = _body()
        status = str(data.get("status", "")).lower()
        if status not in ("present", "excused", "sick", "absent"):
            return _error("Status presensi tidak valid.")
        note = str(data.get("note", "")).strip()
        execute(
            """INSERT INTO attendance (activity_id, member_id, status, note, recorded_at, corrected_by)
               VALUES (%s,%s,%s,%s,NOW(),%s)
               ON DUPLICATE KEY UPDATE status=VALUES(status), note=VALUES(note), recorded_at=NOW(), corrected_by=VALUES(corrected_by)""",
            (activity_id, member_id, status, note, user["id"])
        )
        return jsonify({"message": "Presensi dikoreksi oleh pengurus."})

    @app.delete("/api/activities/<int:activity_id>/attendance/<int:member_id>")
    @admin_required
    def attendance_delete(user, activity_id, member_id):
        execute("DELETE FROM attendance WHERE activity_id=%s AND member_id=%s", (activity_id, member_id))
        return jsonify({"message": "Catatan presensi dihapus."})

    @app.get("/api/attendance/me")
    @login_required
    def attendance_mine(user):
        rows = fetch_all(
            """SELECT at.id, at.status, at.note, at.recorded_at, a.id AS activity_id,
                      a.title, a.starts_at, a.ends_at
               FROM attendance at JOIN activities a ON a.id=at.activity_id
               WHERE at.member_id=%s ORDER BY a.starts_at DESC LIMIT 100""",
            (user["id"],)
        )
        return jsonify({"attendance": _json_rows(rows)})

    @app.get("/api/announcements")
    def announcements_list():
        user = _current_user()
        if user and user["role"] == "admin":
            rows = fetch_all("SELECT id, title, body, is_public, created_at FROM announcements ORDER BY created_at DESC LIMIT 100")
        else:
            rows = fetch_all("SELECT id, title, body, is_public, created_at FROM announcements WHERE is_public=1 ORDER BY created_at DESC LIMIT 100")
        return jsonify({"announcements": _json_rows(rows)})

    @app.post("/api/announcements")
    @admin_required
    def announcements_create(user):
        data = _body()
        title = str(data.get("title", "")).strip()
        body = str(data.get("body", "")).strip()
        if len(title) < 3 or len(body) < 3:
            return _error("Judul dan isi pengumuman wajib diisi.")
        announcement_id = execute(
            "INSERT INTO announcements (title, body, is_public, created_by) VALUES (%s,%s,%s,%s)",
            (title, body, 1 if data.get("is_public", True) else 0, user["id"])
        )
        return jsonify({"message": "Pengumuman diterbitkan.", "id": announcement_id}), 201

    @app.put("/api/announcements/<int:announcement_id>")
    @admin_required
    def announcements_update(user, announcement_id):
        data = _body()
        changed = execute(
            "UPDATE announcements SET title=%s, body=%s, is_public=%s WHERE id=%s",
            (str(data.get("title", "")).strip(), str(data.get("body", "")).strip(), 1 if data.get("is_public", True) else 0, announcement_id)
        )
        if not changed:
            return _error("Pengumuman tidak ditemukan.", 404)
        return jsonify({"message": "Pengumuman diperbarui."})

    @app.delete("/api/announcements/<int:announcement_id>")
    @admin_required
    def announcements_delete(user, announcement_id):
        changed = execute("DELETE FROM announcements WHERE id=%s", (announcement_id,))
        if not changed:
            return _error("Pengumuman tidak ditemukan.", 404)
        return jsonify({"message": "Pengumuman dihapus."})

    @app.get("/api/members")
    @admin_required
    def members_list(user):
        rows = fetch_all("SELECT id, name, email, role, is_active, created_at FROM users ORDER BY created_at DESC LIMIT 500")
        return jsonify({"members": _json_rows(rows)})

    @app.post("/api/members")
    @admin_required
    def members_create(user):
        data = _body()
        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        role = str(data.get("role", "member")).lower()
        if len(name) < 3 or "@" not in email or len(password) < 8:
            return _error("Nama, email valid, dan kata sandi minimal 8 karakter wajib diisi.")
        if role not in ("member", "admin"):
            return _error("Role tidak valid.")
        try:
            member_id = execute(
                "INSERT INTO users (name, email, password_hash, role, is_active) VALUES (%s,%s,%s,%s,1)",
                (name, email, generate_password_hash(password, method="scrypt"), role)
            )
        except Exception:
            return _error("Email sudah digunakan atau data anggota tidak valid.", 409)
        return jsonify({"message": "Akun berhasil dibuat.", "id": member_id}), 201

    @app.patch("/api/members/<int:member_id>")
    @admin_required
    def members_update(user, member_id):
        data = _body()
        execute("UPDATE users SET is_active=%s WHERE id=%s", (1 if data.get("is_active") else 0, member_id))
        return jsonify({"message": "Status anggota diperbarui."})

    @app.post("/api/members/<int:member_id>/reset-password")
    @admin_required
    def members_reset_password(user, member_id):
        password = str(_body().get("password", ""))
        if len(password) < 8:
            return _error("Kata sandi minimal 8 karakter.")
        changed = execute("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(password, method="scrypt"), member_id))
        if not changed:
            return _error("Anggota tidak ditemukan.", 404)
        return jsonify({"message": "Kata sandi anggota berhasil direset."})

    @app.get("/api/reports/attendance.csv")
    @admin_required
    def attendance_report(user):
        rows = fetch_all(
            """SELECT a.title AS kegiatan, a.starts_at AS waktu, u.name AS anggota, u.email,
                      COALESCE(at.status, 'absent') AS status, COALESCE(at.note, '') AS keterangan,
                      at.recorded_at AS dicatat_pada
               FROM activities a CROSS JOIN users u
               LEFT JOIN attendance at ON at.activity_id=a.id AND at.member_id=u.id
               WHERE u.role='member' ORDER BY a.starts_at DESC, u.name ASC LIMIT 10000"""
        )
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Kegiatan", "Waktu", "Anggota", "Email", "Status", "Keterangan", "Dicatat Pada"])
        for row in rows:
            writer.writerow([row.get("kegiatan"), row.get("waktu"), row.get("anggota"), row.get("email"), row.get("status"), row.get("keterangan"), row.get("dicatat_pada")])
        response = make_response(output.getvalue())
        response.headers["Content-Type"] = "text/csv; charset=utf-8"
        response.headers["Content-Disposition"] = "attachment; filename=rekap-presensi-orgatech.csv"
        return response

    frontend_dir = os.getenv("FRONTEND_DIR", "/app/frontend")

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def frontend(path):
        if path == "api" or path.startswith("api/"):
            abort(404)
        candidate = os.path.join(frontend_dir, path)
        if path and os.path.isfile(candidate):
            return send_from_directory(frontend_dir, path)
        if path and "." in os.path.basename(path):
            abort(404)
        index_path = os.path.join(frontend_dir, "index.html")
        if not os.path.isfile(index_path):
            return "Frontend belum tersedia. Periksa hasil build SvelteKit.", 503
        return send_from_directory(frontend_dir, "index.html")

    return app
