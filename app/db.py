"""SQLite storage: profiles, library (favourites + watchlist), installed add-ons, settings."""

import json
import sqlite3
import time
import uuid
from pathlib import Path

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id          TEXT PRIMARY KEY,
    locale      TEXT DEFAULT 'ar',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS library (
    profile_id  TEXT NOT NULL,
    item_type   TEXT NOT NULL,
    item_id     TEXT NOT NULL,
    list_name   TEXT NOT NULL,
    payload     TEXT NOT NULL,
    added_at    TEXT NOT NULL,
    PRIMARY KEY (profile_id, item_type, item_id, list_name)
);

CREATE TABLE IF NOT EXISTS addons (
    id          TEXT PRIMARY KEY,
    transport   TEXT NOT NULL,
    url         TEXT,
    manifest    TEXT NOT NULL,
    enabled     INTEGER NOT NULL DEFAULT 1,
    added_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    profile_id  TEXT NOT NULL,
    key         TEXT NOT NULL,
    value       TEXT,
    PRIMARY KEY (profile_id, key)
);
"""

LISTS = ("favourites", "watchlist")


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = current_app.config["DATABASE_PATH"]
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        g.db = conn
    return g.db


def close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db(app) -> None:
    path = app.config["DATABASE_PATH"]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
    app.teardown_appcontext(close_db)


# --- profiles ---------------------------------------------------------

def ensure_profile(profile_id: str | None, locale: str = "ar") -> str:
    pid = (profile_id or "").strip() or str(uuid.uuid4())
    db = get_db()
    db.execute(
        "INSERT OR IGNORE INTO profiles (id, locale, created_at) VALUES (?, ?, ?)",
        (pid, locale, now()),
    )
    db.commit()
    return pid


# --- library ----------------------------------------------------------

def library_items(profile_id: str, list_name: str | None = None) -> list[dict]:
    db = get_db()
    if list_name:
        rows = db.execute(
            "SELECT * FROM library WHERE profile_id=? AND list_name=? ORDER BY added_at DESC",
            (profile_id, list_name),
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM library WHERE profile_id=? ORDER BY added_at DESC", (profile_id,)
        ).fetchall()
    out = []
    for row in rows:
        try:
            item = json.loads(row["payload"])
        except (TypeError, ValueError):
            item = {}
        item.update(
            {
                "type": row["item_type"],
                "id": row["item_id"],
                "list": row["list_name"],
                "added_at": row["added_at"],
            }
        )
        out.append(item)
    return out


def library_add(profile_id: str, item_type: str, item_id: str, list_name: str, payload: dict) -> dict:
    if list_name not in LISTS:
        raise ValueError("unknown list")
    db = get_db()
    db.execute(
        "INSERT OR REPLACE INTO library (profile_id, item_type, item_id, list_name, payload, added_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (profile_id, item_type, item_id, list_name, json.dumps(payload, ensure_ascii=False), now()),
    )
    db.commit()
    return {"type": item_type, "id": item_id, "list": list_name, "added_at": now()}


def library_remove(profile_id: str, item_type: str, item_id: str, list_name: str | None = None) -> int:
    db = get_db()
    if list_name:
        cur = db.execute(
            "DELETE FROM library WHERE profile_id=? AND item_type=? AND item_id=? AND list_name=?",
            (profile_id, item_type, item_id, list_name),
        )
    else:
        cur = db.execute(
            "DELETE FROM library WHERE profile_id=? AND item_type=? AND item_id=?",
            (profile_id, item_type, item_id),
        )
    db.commit()
    return cur.rowcount


# --- add-ons ----------------------------------------------------------

def addon_rows() -> list[dict]:
    rows = get_db().execute("SELECT * FROM addons ORDER BY added_at ASC").fetchall()
    out = []
    for row in rows:
        try:
            manifest = json.loads(row["manifest"])
        except (TypeError, ValueError):
            manifest = {}
        out.append(
            {
                "id": row["id"],
                "transport": row["transport"],
                "url": row["url"],
                "manifest": manifest,
                "enabled": bool(row["enabled"]),
                "added_at": row["added_at"],
            }
        )
    return out


def addon_upsert(addon_id: str, transport: str, url: str | None, manifest: dict, enabled: bool = True) -> None:
    db = get_db()
    db.execute(
        "INSERT OR REPLACE INTO addons (id, transport, url, manifest, enabled, added_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (addon_id, transport, url, json.dumps(manifest, ensure_ascii=False), int(enabled), now()),
    )
    db.commit()


def addon_set_enabled(addon_id: str, enabled: bool) -> bool:
    db = get_db()
    cur = db.execute("UPDATE addons SET enabled=? WHERE id=?", (int(enabled), addon_id))
    db.commit()
    return cur.rowcount > 0


def addon_delete(addon_id: str) -> int:
    db = get_db()
    cur = db.execute("DELETE FROM addons WHERE id=?", (addon_id,))
    db.commit()
    return cur.rowcount


# --- settings ---------------------------------------------------------

def setting_get(profile_id: str, key: str, default=None):
    row = get_db().execute(
        "SELECT value FROM settings WHERE profile_id=? AND key=?", (profile_id, key)
    ).fetchone()
    return row["value"] if row else default


def setting_set(profile_id: str, key: str, value: str) -> None:
    db = get_db()
    db.execute(
        "INSERT OR REPLACE INTO settings (profile_id, key, value) VALUES (?, ?, ?)",
        (profile_id, key, value),
    )
    db.commit()
