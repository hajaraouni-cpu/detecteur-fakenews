"""Base de données : SQLite en local, PostgreSQL si DATABASE_URL est défini."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

import config


def now():
    return datetime.now(timezone.utc).isoformat()


def _is_postgres():
    return config.get("DATABASE_URL").startswith(("postgres://", "postgresql://"))


@contextmanager
def _connect():
    if _is_postgres():
        import psycopg2
        from psycopg2.extras import RealDictCursor
        conn = psycopg2.connect(config.get("DATABASE_URL"), cursor_factory=RealDictCursor)
    else:
        conn = sqlite3.connect(config.get("SQLITE_PATH", "verifinfo.db"), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _run(sql, params=(), fetch=None):
    with _connect() as conn:
        cur = conn.cursor()
        if _is_postgres():
            sql = sql.replace("?", "%s")
        cur.execute(sql, params)
        if fetch == "one":
            row = cur.fetchone()
            return dict(row) if row else None
        if fetch == "all":
            return [dict(r) for r in cur.fetchall()]
        return None


def init_db():
    key = "SERIAL PRIMARY KEY" if _is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    _run(f"""CREATE TABLE IF NOT EXISTS users (
        id {key},
        nom_complet TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        mot_de_passe_hash TEXT NOT NULL,
        email_verifie INTEGER NOT NULL DEFAULT 0,
        code_otp TEXT,
        expiration_otp TEXT,
        otp_envoi TEXT,
        otp_tentatives INTEGER NOT NULL DEFAULT 0,
        date_creation TEXT NOT NULL)""")
    _run(f"""CREATE TABLE IF NOT EXISTS conversations (
        id {key},
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        titre TEXT NOT NULL,
        date_creation TEXT NOT NULL,
        date_mise_a_jour TEXT NOT NULL)""")
    _run(f"""CREATE TABLE IF NOT EXISTS messages (
        id {key},
        conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL,
        contenu TEXT NOT NULL,
        statut TEXT,
        score INTEGER,
        date_creation TEXT NOT NULL)""")


def get_user(email):
    return _run("SELECT * FROM users WHERE email = ?", (email,), "one")


def create_user(nom, email, password_hash):
    _run("INSERT INTO users (nom_complet, email, mot_de_passe_hash, date_creation) VALUES (?, ?, ?, ?)",
         (nom, email, password_hash, now()))


def update_pending_user(email, nom, password_hash):
    _run("UPDATE users SET nom_complet = ?, mot_de_passe_hash = ? WHERE email = ? AND email_verifie = 0",
         (nom, password_hash, email))


def set_otp(email, code_hash, expiration):
    _run("UPDATE users SET code_otp = ?, expiration_otp = ?, otp_envoi = ?, otp_tentatives = 0 WHERE email = ?",
         (code_hash, expiration, now(), email))


def add_otp_attempt(email):
    _run("UPDATE users SET otp_tentatives = otp_tentatives + 1 WHERE email = ?", (email,))


def mark_verified(email):
    _run("UPDATE users SET email_verifie = 1, code_otp = NULL, expiration_otp = NULL WHERE email = ?", (email,))


def list_conversations(user_id):
    return _run("SELECT * FROM conversations WHERE user_id = ? ORDER BY date_mise_a_jour DESC",
                (user_id,), "all")


def create_conversation(user_id, titre):
    stamp = now()
    row = _run("INSERT INTO conversations (user_id, titre, date_creation, date_mise_a_jour) "
               "VALUES (?, ?, ?, ?) RETURNING id", (user_id, titre, stamp, stamp), "one")
    return row["id"]


def _owns(conversation_id, user_id):
    return _run("SELECT id FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id), "one") is not None


def rename_conversation(conversation_id, user_id, titre):
    _run("UPDATE conversations SET titre = ? WHERE id = ? AND user_id = ?",
         (titre, conversation_id, user_id))


def delete_conversation(conversation_id, user_id):
    if _owns(conversation_id, user_id):
        _run("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        _run("DELETE FROM conversations WHERE id = ?", (conversation_id,))


def add_message(conversation_id, user_id, role, contenu, statut=None, score=None):
    if not _owns(conversation_id, user_id):
        raise PermissionError("Conversation introuvable.")
    _run("INSERT INTO messages (conversation_id, role, contenu, statut, score, date_creation) "
         "VALUES (?, ?, ?, ?, ?, ?)", (conversation_id, role, contenu, statut, score, now()))
    _run("UPDATE conversations SET date_mise_a_jour = ? WHERE id = ?", (now(), conversation_id))


def list_messages(conversation_id, user_id):
    if not _owns(conversation_id, user_id):
        return []
    return _run("SELECT * FROM messages WHERE conversation_id = ? ORDER BY id", (conversation_id,), "all")
