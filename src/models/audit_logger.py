import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.database.db import get_db_connection

VALID_AUDIT_STATUSES = ("SUCCESS", "FAILURE", "DENIED", "CHALLENGE")

SAFE_DETAIL_KEYS = (
    "email",
    "courseCode",
    "course_code",
    "sectionId",
    "section_id",
    "requestType",
    "request_id",
    "decision",
    "studentId",
    "student_id",
    "newAdvisorId",
    "new_advisor_id",
    "advisorId",
    "days",
    "timeSlot",
    "room",
    "instructor",
    "capacity",
    "credits",
    "requestedCredits",
    "strategy",
    "reason",
    "decisionNote",
)


def ensure_audit_table(conn: sqlite3.Connection) -> None:
    """Create AUDIT_LOGS table and indexes if an existing SQLite DB predates FR-26."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS AUDIT_LOGS (
            logId       VARCHAR(36)  NOT NULL,
            timestamp   DATETIME     NOT NULL,
            action      VARCHAR(60)  NOT NULL,
            status      VARCHAR(20)  NOT NULL CHECK (status IN ('SUCCESS', 'FAILURE', 'DENIED', 'CHALLENGE')),
            actorUserId VARCHAR(36),
            actorEmail  VARCHAR(120),
            actorRole   VARCHAR(30),
            httpMethod  VARCHAR(10)  NOT NULL,
            path        VARCHAR(255) NOT NULL,
            statusCode  INT          NOT NULL,
            ipAddress   VARCHAR(45),
            details     TEXT,
            PRIMARY KEY (logId)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp ON AUDIT_LOGS(timestamp DESC)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON AUDIT_LOGS(action)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_logs_status ON AUDIT_LOGS(status)"
    )


def sanitize_details(raw: Optional[Dict[str, Any]]) -> str:
    """Keep only allowlisted, non-sensitive keys and truncate safely."""
    if not raw or not isinstance(raw, dict):
        return ""
    safe: Dict[str, Any] = {}
    for key in SAFE_DETAIL_KEYS:
        if key in raw and raw[key] not in (None, ""):
            safe[key] = str(raw[key])[:200]
    if not safe:
        return ""
    return json.dumps(safe, ensure_ascii=False)[:1000]


def record_audit_event(
    action: str,
    status: str,
    http_method: str,
    path: str,
    status_code: int,
    actor_user_id: Optional[str] = None,
    actor_email: Optional[str] = None,
    actor_role: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[str]:
    """Persist an audit log row. Safe to call with or without an existing connection."""
    owns_conn = conn is None
    active_conn: Optional[sqlite3.Connection] = None
    try:
        active_conn = conn if conn is not None else get_db_connection()
        ensure_audit_table(active_conn)
        log_id = str(uuid.uuid4())
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        normalized_status = status if status in VALID_AUDIT_STATUSES else "FAILURE"
        details_text = sanitize_details(details)
        active_conn.execute(
            """
            INSERT INTO AUDIT_LOGS (
                logId, timestamp, action, status,
                actorUserId, actorEmail, actorRole,
                httpMethod, path, statusCode, ipAddress, details
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                log_id,
                timestamp,
                str(action)[:60],
                normalized_status,
                str(actor_user_id)[:36] if actor_user_id else None,
                str(actor_email)[:120] if actor_email else None,
                str(actor_role)[:30] if actor_role else None,
                str(http_method)[:10].upper(),
                str(path)[:255],
                int(status_code),
                str(ip_address)[:45] if ip_address else None,
                details_text,
            ),
        )
        if owns_conn:
            active_conn.commit()
        return log_id
    except Exception:
        return None
    finally:
        if owns_conn and active_conn is not None:
            try:
                active_conn.close()
            except Exception:
                pass


def fetch_audit_logs(
    conn: sqlite3.Connection,
    action: Optional[str] = None,
    status: Optional[str] = None,
    role: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
) -> List[Dict[str, Any]]:
    """Query AUDIT_LOGS with parameterized filters ordered newest first."""
    ensure_audit_table(conn)
    conn.row_factory = sqlite3.Row
    conditions: List[str] = []
    params: List[Any] = []

    if action:
        conditions.append("action = ?")
        params.append(action.strip())
    if status and status.upper() in VALID_AUDIT_STATUSES:
        conditions.append("status = ?")
        params.append(status.strip().upper())
    if role:
        conditions.append("actorRole = ?")
        params.append(role.strip())
    if search:
        pattern = "%" + search.strip() + "%"
        conditions.append(
            "(action LIKE ? OR COALESCE(actorEmail, '') LIKE ? OR path LIKE ? OR COALESCE(details, '') LIKE ?)"
        )
        params.extend([pattern, pattern, pattern, pattern])

    where_sql = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    safe_limit = max(1, min(int(limit), 500))
    params.append(safe_limit)

    rows = conn.execute(
        f"""
        SELECT logId, timestamp, action, status,
               actorUserId, actorEmail, actorRole,
               httpMethod, path, statusCode, ipAddress, details
        FROM AUDIT_LOGS
        {where_sql}
        ORDER BY timestamp DESC, rowid DESC
        LIMIT ?
        """,
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def get_audit_summary(conn: sqlite3.Connection) -> Dict[str, int]:
    """Return high-level counts for the Admin Audit Log dashboard cards."""
    ensure_audit_table(conn)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END), 0) AS successes,
            COALESCE(SUM(CASE WHEN status IN ('FAILURE', 'DENIED') THEN 1 ELSE 0 END), 0) AS alerts,
            COALESCE(SUM(CASE WHEN action LIKE 'AUTH_%' THEN 1 ELSE 0 END), 0) AS auth_events,
            COALESCE(SUM(CASE WHEN action LIKE 'ADMIN_%' THEN 1 ELSE 0 END), 0) AS admin_events
        FROM AUDIT_LOGS
        """
    ).fetchone()
    if not row:
        return {"total": 0, "successes": 0, "alerts": 0, "auth_events": 0, "admin_events": 0}
    return {
        "total": int(row["total"]),
        "successes": int(row["successes"]),
        "alerts": int(row["alerts"]),
        "auth_events": int(row["auth_events"]),
        "admin_events": int(row["admin_events"]),
    }


def list_audit_actions(conn: sqlite3.Connection) -> List[str]:
    """Return distinct recorded action names for filter dropdowns."""
    ensure_audit_table(conn)
    rows = conn.execute(
        "SELECT DISTINCT action FROM AUDIT_LOGS ORDER BY action ASC"
    ).fetchall()
    return [row[0] for row in rows if row[0]]