import os

import mysql.connector
from flask import g


def get_db():
    if "orgatech_db" not in g:
        connection = mysql.connector.connect(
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
        cursor = connection.cursor()
        cursor.execute("SET time_zone = '+07:00'")
        cursor.close()
        g.orgatech_db = connection
    return g.orgatech_db


def fetch_one(sql, params=()):
    cursor = get_db().cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchone()
    finally:
        cursor.close()


def fetch_all(sql, params=()):
    cursor = get_db().cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        cursor.close()


def execute(sql, params=()):
    connection = get_db()
    cursor = connection.cursor()
    try:
        cursor.execute(sql, params)
        connection.commit()
        return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()


def close_db(error=None):
    connection = g.pop("orgatech_db", None)
    if connection is not None:
        if error:
            connection.rollback()
        connection.close()
