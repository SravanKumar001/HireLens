import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(os.getenv("HIRELENS_DATA_DIR") or Path(__file__).resolve().parent) / "hirelens.db"
UPLOAD_DIR = Path(__file__).resolve().parents[1] / "uploads"


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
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


def _now():
    return datetime.now(timezone.utc).isoformat()


def init_db():
    with connect() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                result_json TEXT NOT NULL,
                evidence_coverage REAL NOT NULL,
                role_title TEXT,
                created_at TEXT NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                document_type TEXT NOT NULL,
                filename TEXT NOT NULL,
                extension TEXT NOT NULL,
                extracted_text TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(analyses)")}
        if "user_id" not in columns:
            conn.execute("ALTER TABLE analyses ADD COLUMN user_id TEXT REFERENCES users(id)")
        if "is_saved" not in columns:
            conn.execute("ALTER TABLE analyses ADD COLUMN is_saved INTEGER NOT NULL DEFAULT 1")
        conn.execute("CREATE INDEX IF NOT EXISTS analyses_user_created ON analyses(user_id, created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS documents_user_type_created ON documents(user_id, document_type, created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS sessions_expiration ON sessions(expires_at)")


def user_count():
    init_db()
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def create_user(user_id, email, display_name, password_hash):
    init_db()
    with connect() as conn:
        is_first_user = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        conn.execute(
            "INSERT INTO users (id, email, display_name, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, email.lower(), display_name, password_hash, _now()),
        )
        if is_first_user:
            legacy = conn.execute(
                "SELECT id, payload_json, created_at FROM analyses WHERE user_id IS NULL"
            ).fetchall()
            conn.execute("UPDATE analyses SET user_id=? WHERE user_id IS NULL", (user_id,))
            upload_dir = UPLOAD_DIR
            for row in legacy:
                payload = json.loads(row["payload_json"])
                for key, document_type, filename_key, text_key, metadata_key in (
                    ("resume_document_id", "resume", "resume_filename", "resume_text", "resume_metadata"),
                    ("jd_document_id", "job_description", "jd_filename", "jd_text", None),
                ):
                    document_id = payload.get(key)
                    if not document_id:
                        continue
                    filename = Path(payload.get(filename_key) or f"{document_type}-{document_id}").name
                    extension = Path(filename).suffix.lower()
                    storage_path = upload_dir / f"{document_id}{extension}"
                    metadata = payload.get(metadata_key) if metadata_key else {}
                    conn.execute(
                        """INSERT OR IGNORE INTO documents
                        (id, user_id, document_type, filename, extension, extracted_text,
                         metadata_json, storage_path, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            document_id,
                            user_id,
                            document_type,
                            filename,
                            extension,
                            payload.get(text_key, ""),
                            json.dumps(metadata or {}),
                            str(storage_path) if storage_path.is_file() else "",
                            row["created_at"],
                        ),
                    )
            if upload_dir.is_dir():
                for path in upload_dir.iterdir():
                    if path.is_file() and not conn.execute(
                        "SELECT 1 FROM documents WHERE user_id=? AND storage_path=?",
                        (user_id, str(path)),
                    ).fetchone():
                        conn.execute(
                            """INSERT OR IGNORE INTO documents
                            (id, user_id, document_type, filename, extension, extracted_text,
                             metadata_json, storage_path, created_at)
                            VALUES (?, ?, 'legacy', ?, ?, '', '{}', ?, ?)""",
                            (
                                f"legacy-{path.name}",
                                user_id,
                                path.name,
                                path.suffix.lower(),
                                str(path),
                                _now(),
                            ),
                        )


def get_user(user_id):
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT id, email, display_name, created_at FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_email(email):
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT id, email, display_name, password_hash FROM users WHERE email=? COLLATE NOCASE",
            (email.lower(),),
        ).fetchone()
    return dict(row) if row else None


def update_user_profile(user_id, email, display_name):
    init_db()
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE users SET email=?, display_name=? WHERE id=?",
            (email.lower(), display_name, user_id),
        )
    return cursor.rowcount > 0


def update_password(user_id, password_hash):
    init_db()
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (password_hash, user_id),
        )
    return cursor.rowcount > 0


def create_session(token_hash, user_id, expires_at):
    init_db()
    with connect() as conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_hash, user_id, expires_at),
        )


def get_session_user(token_hash):
    init_db()
    with connect() as conn:
        row = conn.execute(
            """SELECT users.id, users.email, users.display_name, users.created_at
            FROM sessions JOIN users ON users.id=sessions.user_id
            WHERE sessions.token_hash=? AND sessions.expires_at>?""",
            (token_hash, _now()),
        ).fetchone()
    return dict(row) if row else None


def delete_session(token_hash):
    init_db()
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))


def delete_user(user_id):
    init_db()
    deletion = list_user_data_for_deletion(user_id)
    with connect() as conn:
        conn.execute("DELETE FROM analyses WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM documents WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    return deletion


def list_user_data_for_deletion(user_id):
    init_db()
    with connect() as conn:
        analyses = conn.execute(
            "SELECT id FROM analyses WHERE user_id=?", (user_id,)
        ).fetchall()
        documents = conn.execute(
            "SELECT storage_path FROM documents WHERE user_id=? AND storage_path!=''",
            (user_id,),
        ).fetchall()
    paths = {row["storage_path"] for row in documents}
    return {
        "analysis_ids": [row["id"] for row in analyses],
        "document_paths": sorted(paths),
    }


def create_analysis(analysis_id, payload, result, user_id):
    init_db()
    with connect() as conn:
        conn.execute(
            """INSERT INTO analyses
            (id, payload_json, result_json, evidence_coverage, role_title, created_at, user_id, is_saved)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0)""",
            (
                analysis_id,
                json.dumps(payload),
                json.dumps(result),
                float(result.get("evidence_coverage", 0)),
                result.get("role_title"),
                _now(),
                user_id,
            ),
        )


def list_analyses(user_id, query="", saved_only=False):
    init_db()
    with connect() as conn:
        sql = "SELECT id, payload_json, evidence_coverage, role_title, created_at, is_saved, json_extract(result_json, '$.scoring_version') AS scoring_version FROM analyses WHERE user_id=?"
        params = [user_id]
        if saved_only:
            sql += " AND is_saved=1"
        sql += " ORDER BY created_at DESC"
        rows = conn.execute(sql, params).fetchall()
    search = query.strip().casefold()
    results = []
    for row in rows:
        payload = json.loads(row["payload_json"])
        resume_filename = payload.get("resume_filename", "")
        jd_filename = payload.get("jd_filename", "")
        result = {
            "id": row["id"],
            "evidence_coverage": row["evidence_coverage"],
            "role_title": row["role_title"],
            "created_at": row["created_at"],
            "is_saved": bool(row["is_saved"]),
            "resume_filename": resume_filename,
            "jd_filename": jd_filename,
            "mode": payload.get("mode", "local"),
            "legacy": row["scoring_version"] != 2,
        }
        searchable = " ".join((result["role_title"] or "", resume_filename, jd_filename)).casefold()
        if not search or search in searchable:
            results.append(result)
    return results


def get_analysis(analysis_id, user_id):
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT id, result_json, created_at, is_saved FROM analyses WHERE id=? AND user_id=?",
            (analysis_id, user_id),
        ).fetchone()
    if not row:
        return None
    result = json.loads(row["result_json"])
    result["analysis_id"] = row["id"]
    result["created_at"] = row["created_at"]
    result["is_saved"] = bool(row["is_saved"])
    return result


def get_analysis_payload(analysis_id, user_id):
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT payload_json FROM analyses WHERE id=? AND user_id=?",
            (analysis_id, user_id),
        ).fetchone()
    return json.loads(row["payload_json"]) if row else None


def set_analysis_saved(analysis_id, user_id, is_saved):
    init_db()
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE analyses SET is_saved=? WHERE id=? AND user_id=?",
            (int(is_saved), analysis_id, user_id),
        )
    return cursor.rowcount > 0


def delete_analysis(analysis_id, user_id):
    init_db()
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM analyses WHERE id=? AND user_id=?",
            (analysis_id, user_id),
        )
    return cursor.rowcount > 0


def create_document(document):
    init_db()
    with connect() as conn:
        conn.execute(
            """INSERT INTO documents
            (id, user_id, document_type, filename, extension, extracted_text,
             metadata_json, storage_path, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                document["id"],
                document["user_id"],
                document["document_type"],
                document["filename"],
                document["extension"],
                document["extracted_text"],
                json.dumps(document.get("metadata") or {}),
                document["storage_path"],
                _now(),
            ),
        )


def list_documents(user_id, document_type="resume", query=""):
    init_db()
    with connect() as conn:
        rows = conn.execute(
            """SELECT id, filename, extension, metadata_json, created_at
            FROM documents WHERE user_id=? AND document_type=?
            ORDER BY created_at DESC""",
            (user_id, document_type),
        ).fetchall()
    search = query.strip().casefold()
    documents = []
    for row in rows:
        item = {
            "id": row["id"],
            "filename": row["filename"],
            "extension": row["extension"],
            "metadata": json.loads(row["metadata_json"]),
            "created_at": row["created_at"],
        }
        if not search or search in item["filename"].casefold():
            documents.append(item)
    return documents


def get_document(document_id, user_id):
    init_db()
    with connect() as conn:
        row = conn.execute(
            """SELECT id, user_id, document_type, filename, extension, extracted_text,
            metadata_json, storage_path, created_at FROM documents WHERE id=? AND user_id=?""",
            (document_id, user_id),
        ).fetchone()
    if not row:
        return None
    document = dict(row)
    document["metadata"] = json.loads(document.pop("metadata_json"))
    return document


def delete_document(document_id, user_id):
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT storage_path FROM documents WHERE id=? AND user_id=?",
            (document_id, user_id),
        ).fetchone()
        if not row:
            return None
        conn.execute("DELETE FROM documents WHERE id=? AND user_id=?", (document_id, user_id))
    return row["storage_path"]
