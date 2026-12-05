import os
import sys
import time
from pathlib import Path

import mysql.connector
from werkzeug.security import generate_password_hash


def connect():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "db"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME", "orgatech"),
        user=os.getenv("DB_USER", "orgatech"),
        password=os.getenv("DB_PASSWORD", ""),
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
        connection_timeout=8,
        autocommit=False,
    )


def main():
    connection = None
    for attempt in range(1, 61):
        try:
            connection = connect()
            break
        except mysql.connector.Error as exc:
            print(f"[migrate] Menunggu MySQL ({attempt}/60): {exc}", flush=True)
            time.sleep(2)
    if connection is None:
        raise RuntimeError("MySQL tidak dapat dijangkau setelah 120 detik.")

    try:
        cursor = connection.cursor()
        cursor.execute("SET time_zone = '+07:00'")
        sql_path = Path(__file__).resolve().parent.parent / "migrations" / "001_init.sql"
        sql_text = sql_path.read_text(encoding="utf-8")
        for statement in sql_text.split(";"):
            statement = statement.strip()
            if statement:
                cursor.execute(statement)
        connection.commit()

        admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        admin_name = os.getenv("ADMIN_NAME", "Administrator Orgatech").strip() or "Administrator Orgatech"
        cursor.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
        existing_admin = cursor.fetchone()
        if not existing_admin:
            if not admin_email or len(admin_password) < 8:
                raise RuntimeError("Admin pertama belum ada. Isi ADMIN_EMAIL dan ADMIN_PASSWORD (minimal 8 karakter) pada Environment Dokploy.")
            cursor.execute(
                "INSERT INTO users (name,email,password_hash,role,is_active) VALUES (%s,%s,%s,'admin',1)",
                (admin_name, admin_email, generate_password_hash(admin_password, method="scrypt"))
            )
            connection.commit()
            print(f"[migrate] Admin awal dibuat: {admin_email}", flush=True)
        else:
            print("[migrate] Admin sudah ada; akun dan password tidak diubah.", flush=True)
        cursor.close()
        print("[migrate] Database schema siap.", flush=True)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
