from functools import wraps
from typing import Any, Dict

from flask import (
    Blueprint,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from src.database.db import get_db_connection
from src.models.notification_service import (
    VALID_NOTIFICATION_CATEGORIES,
    broadcast_notification_by_role,
    create_notification,
    fetch_user_notifications,
    get_notification_summary,
    mark_all_notifications_read,
    mark_notification_read,
)

notifications_bp = Blueprint("notifications", __name__)

ALLOWED_BROADCAST_ROLES = ("Student", "AcademicAdvisor", "SystemAdmin", "ALL")


def _require_authenticated(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)
    return wrapper


def _require_broadcaster(view_func):
    @wraps(view_func)
    @_require_authenticated
    def wrapper(*args, **kwargs):
        if session.get("role") not in ("SystemAdmin", "AcademicAdvisor"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Forbidden: Advisor or Admin access required"}), 403
            abort(403)
        return view_func(*args, **kwargs)
    return wrapper


def _parse_query_filters() -> Dict[str, Any]:
    category = (request.args.get("category") or "").strip()
    if category not in VALID_NOTIFICATION_CATEGORIES:
        category = ""
    unread_raw = (request.args.get("unread") or "").strip().lower()
    unread_only = unread_raw in ("1", "true", "yes", "on")
    try:
        limit = max(1, min(int(request.args.get("limit", "100")), 300))
    except (TypeError, ValueError):
        limit = 100
    return {"category": category, "unread_only": unread_only, "limit": limit}


def _extract_payload() -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    if request.form:
        payload.update(request.form.to_dict(flat=True))
    json_body = request.get_json(silent=True)
    if isinstance(json_body, dict):
        payload.update(json_body)
    return payload


def _emit_workflow_notifications(method: str, path: str, status_code: int) -> None:
    """Automatically notify affected users after successful FR-27/FR-28 actions."""
    if method != "POST" or status_code >= 400:
        return

    payload = _extract_payload()
    view_args = request.view_args or {}

    # FR-27: Advisor/Admin decided a student's exception request
    if (
        (path.startswith("/exceptions/") or path.startswith("/api/exceptions/"))
        and path.endswith("/decide")
    ):
        request_id = view_args.get("request_id")
        if not request_id:
            return
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT e.requestType, e.status, e.decisionNote, s.userId
                FROM EXCEPTION_REQUESTS e
                JOIN STUDENTS s ON s.studentId = e.studentId
                WHERE e.requestId = ?
                """,
                (request_id,),
            ).fetchone()
            if row:
                decision_text = row["status"]
                note = row["decisionNote"] or ""
                msg = f"Your {row['requestType']} request has been {decision_text}."
                if note:
                    msg += f" Note: {note}"
                create_notification(
                    user_id=row["userId"],
                    category="Exception",
                    title=f"Exception Request {decision_text}",
                    message=msg,
                    related_entity_id=request_id,
                    conn=conn,
                )
                conn.commit()
        finally:
            conn.close()
        return

    # FR-28: Admin reassigned a student to a new advisor
    if path in ("/admin/advisors/reassign", "/api/advisors/reassign"):
        student_id = payload.get("student_id") or payload.get("studentId")
        new_advisor_id = payload.get("new_advisor_id") or payload.get("newAdvisorId")
        if not student_id or not new_advisor_id:
            return
        conn = get_db_connection()
        try:
            stu = conn.execute(
                "SELECT userId FROM STUDENTS WHERE studentId = ?",
                (student_id,),
            ).fetchone()
            adv = conn.execute(
                """
                SELECT a.userId, u.name
                FROM ACADEMIC_ADVISORS a
                JOIN USERS u ON u.userId = a.userId
                WHERE a.advisorId = ?
                """,
                (new_advisor_id,),
            ).fetchone()
            if stu and adv:
                create_notification(
                    user_id=stu["userId"],
                    category="Advisor",
                    title="Academic Advisor Updated",
                    message=f"You have been assigned to Academic Advisor {adv['name']} ({new_advisor_id}).",
                    related_entity_id=new_advisor_id,
                    conn=conn,
                )
                create_notification(
                    user_id=adv["userId"],
                    category="Advisor",
                    title="New Advisee Assigned",
                    message=f"Student {student_id} has been assigned to your advising roster.",
                    related_entity_id=student_id,
                    conn=conn,
                )
                conn.commit()
        finally:
            conn.close()


def register_notification_hooks(app) -> None:
    """Attach lightweight after-request hook for automatic FR-29 notifications."""
    if getattr(app, "_notification_hooks_registered", False):
        return

    @app.after_request
    def _trigger_notifications(response):
        try:
            _emit_workflow_notifications(request.method, request.path, response.status_code)
        except Exception:
            pass
        return response

    app._notification_hooks_registered = True


@notifications_bp.route("/notifications", methods=["GET"])
@_require_authenticated
def view_notifications():
    user_id = session["user_id"]
    filters = _parse_query_filters()
    conn = get_db_connection()
    try:
        items = fetch_user_notifications(
            conn,
            user_id=user_id,
            category=filters["category"] or None,
            unread_only=filters["unread_only"],
            limit=filters["limit"],
        )
        summary = get_notification_summary(conn, user_id)
    finally:
        conn.close()

    return render_template(
        "notifications.html",
        notifications=items,
        summary=summary,
        categories=VALID_NOTIFICATION_CATEGORIES,
        filters=filters,
        user_name=session.get("name"),
        role=session.get("role"),
        can_broadcast=session.get("role") in ("SystemAdmin", "AcademicAdvisor"),
        feedback=request.args.get("msg", ""),
    )


@notifications_bp.route("/api/notifications", methods=["GET"])
@_require_authenticated
def api_list_notifications():
    user_id = session["user_id"]
    filters = _parse_query_filters()
    conn = get_db_connection()
    try:
        items = fetch_user_notifications(
            conn,
            user_id=user_id,
            category=filters["category"] or None,
            unread_only=filters["unread_only"],
            limit=filters["limit"],
        )
        summary = get_notification_summary(conn, user_id)
    finally:
        conn.close()

    return jsonify(
        {
            "notifications": items,
            "unread_count": summary["unread"],
            "summary": summary,
            "filters": filters,
        }
    ), 200


@notifications_bp.route("/notifications/<notification_id>/read", methods=["POST"])
@_require_authenticated
def mark_read_form(notification_id: str):
    conn = get_db_connection()
    try:
        updated = mark_notification_read(conn, notification_id, session["user_id"])
    finally:
        conn.close()
    if not updated:
        abort(404)
    return redirect(url_for("notifications.view_notifications"))


@notifications_bp.route("/api/notifications/<notification_id>/read", methods=["POST"])
@_require_authenticated
def api_mark_read(notification_id: str):
    conn = get_db_connection()
    try:
        updated = mark_notification_read(conn, notification_id, session["user_id"])
        summary = get_notification_summary(conn, session["user_id"])
    finally:
        conn.close()
    if not updated:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"status": "ok", "notificationId": notification_id, "unread_count": summary["unread"]}), 200


@notifications_bp.route("/notifications/read-all", methods=["POST"])
@_require_authenticated
def mark_all_read_form():
    conn = get_db_connection()
    try:
        mark_all_notifications_read(conn, session["user_id"])
    finally:
        conn.close()
    return redirect(url_for("notifications.view_notifications", msg="All notifications marked as read."))


@notifications_bp.route("/api/notifications/read-all", methods=["POST"])
@_require_authenticated
def api_mark_all_read():
    conn = get_db_connection()
    try:
        updated_count = mark_all_notifications_read(conn, session["user_id"])
    finally:
        conn.close()
    return jsonify({"status": "ok", "updated": updated_count, "unread_count": 0}), 200


@notifications_bp.route("/notifications/broadcast", methods=["POST"])
@_require_broadcaster
def broadcast_form():
    payload = _extract_payload()
    target_role = (payload.get("target_role") or "Student").strip()
    category = (payload.get("category") or "Deadline").strip()
    title = (payload.get("title") or "").strip()
    message = (payload.get("message") or "").strip()

    if target_role not in ALLOWED_BROADCAST_ROLES:
        target_role = "Student"
    if category not in VALID_NOTIFICATION_CATEGORIES:
        category = "Deadline"
    if not title or not message:
        return redirect(url_for("notifications.view_notifications", msg="Title and message are required."))

    conn = get_db_connection()
    try:
        sent_count = broadcast_notification_by_role(conn, target_role, category, title, message)
    finally:
        conn.close()
    return redirect(
        url_for("notifications.view_notifications", msg=f"Sent alert to {sent_count} user(s).")
    )


@notifications_bp.route("/api/notifications/broadcast", methods=["POST"])
@_require_broadcaster
def api_broadcast():
    payload = _extract_payload()
    target_role = (payload.get("target_role") or "Student").strip()
    category = (payload.get("category") or "Deadline").strip()
    title = (payload.get("title") or "").strip()
    message = (payload.get("message") or "").strip()

    if target_role not in ALLOWED_BROADCAST_ROLES:
        return jsonify({"error": "Invalid target_role"}), 400
    if category not in VALID_NOTIFICATION_CATEGORIES:
        return jsonify({"error": "Invalid category"}), 400
    if not title or not message:
        return jsonify({"error": "Title and message are required"}), 400

    conn = get_db_connection()
    try:
        sent_count = broadcast_notification_by_role(conn, target_role, category, title, message)
    finally:
        conn.close()
    return jsonify({"status": "ok", "sent_count": sent_count, "target_role": target_role, "category": category}), 201