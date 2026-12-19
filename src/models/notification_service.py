import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.database.db import get_db_connection

VALID_NOTIFICATION_CATEGORIES = (
    "Schedule",
    "Exception",
    "Waitlist",
    "Deadline",
    "Advisor",
    "System",
)


def ensure_notifications_table(conn: sqlite3.Connection) -> None:
    """Create NOTIFICATIONS table and index if an existing SQLite DB predates FR-29."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS NOTIFICATIONS (
            notificationId  VARCHAR(36)  NOT NULL,
            userId          VARCHAR(36)  NOT NULL,
            category        VARCHAR(30)  NOT NULL CHECK (category IN ('Schedule', 'Exception', 'Waitlist', 'Deadline', 'Advisor', 'System')),
            title           VARCHAR(120) NOT NULL,
            message         TEXT         NOT NULL,
            relatedEntityId VARCHAR(36),
            isRead          INT          NOT NULL DEFAULT 0 CHECK (isRead IN (0, 1)),
            createdAt       DATETIME     NOT NULL,
            readAt          DATETIME,
            PRIMARY KEY (notificationId),
            FOREIGN KEY (userId) REFERENCES USERS(userId)
                ON DELETE CASCADE ON UPDATE CASCADE
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON NOTIFICATIONS(userId, isRead, createdAt DESC)"
    )


def create_notification(
    user_id: str,
    category: str,
    title: str,
    message: str,
    related_entity_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[str]:
    """Insert an in-app notification for a specific user."""
    if not user_id or not title or not message:
        return None
    normalized_category = category if category in VALID_NOTIFICATION_CATEGORIES else "System"
    owns_conn = conn is None
    active_conn: Optional[sqlite3.Connection] = None
    try:
        active_conn = conn if conn is not None else get_db_connection()
        ensure_notifications_table(active_conn)
        notification_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        active_conn.execute(
            """
            INSERT INTO NOTIFICATIONS (
                notificationId, userId, category, title, message,
                relatedEntityId, isRead, createdAt, readAt
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, NULL)
            """,
            (
                notification_id,
                str(user_id)[:36],
                normalized_category,
                str(title).strip()[:120],
                str(message).strip()[:1000],
                str(related_entity_id)[:36] if related_entity_id else None,
                created_at,
            ),
        )
        if owns_conn:
            active_conn.commit()
        return notification_id
    except Exception:
        return None
    finally:
        if owns_conn and active_conn is not None:
            try:
                active_conn.close()
            except Exception:
                pass


def broadcast_notification_by_role(
    conn: sqlite3.Connection,
    target_role: str,
    category: str,
    title: str,
    message: str,
    related_entity_id: Optional[str] = None,
) -> int:
    """Broadcast a deadline or system alert to all users of a role (or ALL)."""
    ensure_notifications_table(conn)
    conn.row_factory = sqlite3.Row
    if target_role == "ALL":
        users = conn.execute("SELECT userId FROM USERS").fetchall()
    else:
        users = conn.execute(
            "SELECT userId FROM USERS WHERE role = ?",
            (target_role,),
        ).fetchall()

    created = 0
    for row in users:
        nid = create_notification(
            user_id=row["userId"],
            category=category,
            title=title,
            message=message,
            related_entity_id=related_entity_id,
            conn=conn,
        )
        if nid:
            created += 1
    conn.commit()
    return created


def fetch_user_notifications(
    conn: sqlite3.Connection,
    user_id: str,
    category: Optional[str] = None,
    unread_only: bool = False,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """Fetch notifications belonging strictly to user_id, newest first."""
    ensure_notifications_table(conn)
    conn.row_factory = sqlite3.Row
    conditions = ["userId = ?"]
    params: List[Any] = [user_id]

    if category and category in VALID_NOTIFICATION_CATEGORIES:
        conditions.append("category = ?")
        params.append(category)
    if unread_only:
        conditions.append("isRead = 0")

    safe_limit = max(1, min(int(limit), 300))
    params.append(safe_limit)

    rows = conn.execute(
        f"""
        SELECT notificationId, userId, category, title, message,
               relatedEntityId, isRead, createdAt, readAt
        FROM NOTIFICATIONS
        WHERE {" AND ".join(conditions)}
        ORDER BY isRead ASC, createdAt DESC, rowid DESC
        LIMIT ?
        """,
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def get_notification_summary(conn: sqlite3.Connection, user_id: str) -> Dict[str, int]:
    """Return total, unread, and deadline alert counts for a user."""
    ensure_notifications_table(conn)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN isRead = 0 THEN 1 ELSE 0 END), 0) AS unread,
            COALESCE(SUM(CASE WHEN category = 'Deadline' AND isRead = 0 THEN 1 ELSE 0 END), 0) AS unread_deadlines
        FROM NOTIFICATIONS
        WHERE userId = ?
        """,
        (user_id,),
    ).fetchone()
    if not row:
        return {"total": 0, "unread": 0, "unread_deadlines": 0}
    return {
        "total": int(row["total"]),
        "unread": int(row["unread"]),
        "unread_deadlines": int(row["unread_deadlines"]),
    }


def mark_notification_read(
    conn: sqlite3.Connection,
    notification_id: str,
    user_id: str,
) -> bool:
    """Mark one notification as read only if owned by user_id (IDOR-safe)."""
    ensure_notifications_table(conn)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cursor = conn.execute(
        """
        UPDATE NOTIFICATIONS
        SET isRead = 1, readAt = COALESCE(readAt, ?)
        WHERE notificationId = ? AND userId = ?
        """,
        (now, notification_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def mark_all_notifications_read(conn: sqlite3.Connection, user_id: str) -> int:
    """Mark all unread notifications for user_id as read."""
    ensure_notifications_table(conn)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cursor = conn.execute(
        """
        UPDATE NOTIFICATIONS
        SET isRead = 1, readAt = COALESCE(readAt, ?)
        WHERE userId = ? AND isRead = 0
        """,
        (now, user_id),
    )
    conn.commit()
    return cursor.rowcount