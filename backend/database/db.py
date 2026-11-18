import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "hirelens.db"


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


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


def create_analysis(analysis_id, payload, result):
    init_db()
    with connect() as conn:
        conn.execute(
            "INSERT INTO analyses (id,payload_json,result_json,evidence_coverage,role_title,created_at) VALUES (?,?,?,?,?,?)",
            (
                analysis_id,
                json.dumps(payload),
                json.dumps(result),
                float(result.get("evidence_coverage", 0)),
                result.get("role_title"),
                datetime.now(timezone.utc).isoformat(),
            ),
        )


def list_analyses():
    init_db()
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, evidence_coverage, role_title, created_at FROM analyses ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_analysis(analysis_id):
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id=?", (analysis_id,)).fetchone()
    if not row:
        return None
    result = json.loads(row["result_json"])
    result["analysis_id"] = row["id"]
    result["created_at"] = row["created_at"]
    return result


def delete_analysis(analysis_id):
    init_db()
    payload_ids = []
    with connect() as conn:
        row = conn.execute("SELECT payload_json FROM analyses WHERE id=?", (analysis_id,)).fetchone()
        if row:
            payload = json.loads(row["payload_json"])
            payload_ids = [
                payload.get("resume_document_id"),
                payload.get("jd_document_id"),
            ]
        cursor = conn.execute("DELETE FROM analyses WHERE id=?", (analysis_id,))
    if cursor.rowcount > 0:
        upload_dir = Path(__file__).resolve().parents[1] / "uploads"
        for document_id in payload_ids:
            if document_id:
                for path in upload_dir.glob(f"{document_id}.*"):
                    path.unlink(missing_ok=True)
    return cursor.rowcount > 0
