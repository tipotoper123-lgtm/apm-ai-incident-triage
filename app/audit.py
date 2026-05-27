from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.models import AuditRecord


def init_db(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                severity TEXT NOT NULL,
                route_team TEXT NOT NULL,
                escalation_team TEXT NOT NULL,
                deterministic_confidence REAL NOT NULL,
                ai_confidence REAL NOT NULL,
                approved INTEGER NOT NULL,
                approved_by TEXT NOT NULL,
                notes TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )
        conn.commit()


def write_audit(db_path: str, record: AuditRecord) -> None:
    payload = record.model_dump()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_log (
                incident_id, created_at, severity, route_team, escalation_team,
                deterministic_confidence, ai_confidence, approved, approved_by, notes, payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.incident_id,
                record.created_at,
                record.deterministic_decision.severity,
                record.deterministic_decision.route_team,
                record.deterministic_decision.escalation_team,
                record.deterministic_decision.confidence,
                record.ai_enrichment.confidence,
                1 if record.approved else 0,
                record.approved_by,
                record.notes,
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        conn.commit()


def read_recent_audits(db_path: str, limit: int = 20) -> list[dict]:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT incident_id, created_at, severity, route_team, escalation_team,
                   deterministic_confidence, ai_confidence, approved, approved_by, notes
            FROM audit_log
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]
