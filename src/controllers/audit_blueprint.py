import csv
import io
from functools import wraps
from typing import Any, Dict, Optional, Tuple

from flask import (
    Blueprint,
    Response,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from src.database.db import get_db_connection
from src.models.audit_logger import (
    VALID_AUDIT_STATUSES,
    fetch_audit_logs,
    get_audit_summary,
    list_audit_actions,
    record_audit_event,
)

audit_bp = Blueprint("audit", __name__)


def _require_admin_audit(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login"))
        if session.get("role") != "SystemAdmin":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Forbidden: SystemAdmin access required"}), 403
            abort(403)
        return view_func(*args, **kwargs)
    return wrapper


def _parse_filters() -> Dict[str, Any]:
    raw_limit = request.args.get("limit", "200")
    try:
        limit = max(1, min(int(raw_limit), 500))
    except (TypeError, ValueError):
        limit = 200
    return {
        "action": (request.args.get("action") or "").strip(),
        "status": (request.args.get("status") or "").strip().upper(),
        "role": (request.args.get("role") or "").strip(),
        "search": (request.args.get("q") or "").strip(),
        "limit": limit,
    }


def _csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _collect_safe_request_details() -> Dict[str, Any]:
    details: Dict[str, Any] = {}
    if request.view_args:
        details.update(request.view_args)
    if request.form:
        details.update(request.form.to_dict(flat=True))
    json_body = request.get_json(silent=True)
    if isinstance(json_body, dict):
        details.update(json_body)
    return details


def _classify_audit_event(
    method: str, path: str, status_code: int
) -> Optional[Tuple[str, str]]:
    if path.startswith("/static/") or path == "/favicon.ico":
        return None

    # Authentication trail
    if path == "/login" and method == "POST":
        if session.get("user_id") and status_code in (200, 302, 303):
            return ("AUTH_LOGIN_SUCCESS", "SUCCESS")
        if session.get("pending_2fa_email"):
            return ("AUTH_2FA_CHALLENGE", "CHALLENGE")
        return ("AUTH_LOGIN_FAILED", "FAILURE")

    if path == "/logout":
        return ("AUTH_LOGOUT", "SUCCESS")

    # Audit CSV exports are always tracked
    if path == "/admin/audit-logs/export" and status_code < 400:
        return ("ADMIN_AUDIT_EXPORT", "SUCCESS")

    # Unauthorized / Forbidden access attempts on protected endpoints
    if status_code in (401, 403) and (
        path.startswith("/admin")
        or path.startswith("/advisor")
        or path.startswith("/exceptions")
        or path.startswith("/api/")
    ):
        return ("ACCESS_DENIED", "DENIED")

    # Mutating actions on Admin & Workflow modules
    if method in ("POST", "PUT", "PATCH", "DELETE"):
        outcome = (
            "SUCCESS"
            if status_code < 400
            else ("DENIED" if status_code in (401, 403) else "FAILURE")
        )
        if path.startswith("/admin/advisors/reassign") or path.startswith("/api/advisors/reassign"):
            return ("ADMIN_REASSIGN_ADVISOR", outcome)
        if path.startswith("/admin/courses/add"):
            return ("ADMIN_ADD_COURSE", outcome)
        if path.startswith("/admin/courses/delete") or ("/courses/" in path and "delete" in path):
            return ("ADMIN_DELETE_COURSE", outcome)
        if path.startswith("/admin/sections/add"):
            return ("ADMIN_ADD_SECTION", outcome)
        if path.startswith("/admin/sections/delete") or ("/sections/" in path and "delete" in path):
            return ("ADMIN_DELETE_SECTION", outcome)
        if path.startswith("/admin") or path.startswith("/api/admin"):
            return ("ADMIN_ACTION", outcome)
        if path.startswith("/exceptions") or path.startswith("/api/exceptions"):
            if "decide" in path:
                return ("WORKFLOW_EXCEPTION_DECIDE", outcome)
            return ("WORKFLOW_EXCEPTION_SUBMIT", outcome)

    return None


def register_audit_hooks(app) -> None:
    """Attach lightweight before/after request hooks to record FR-26 audit trails."""
    if getattr(app, "_audit_hooks_registered", False):
        return

    @app.before_request
    def _capture_audit_actor():
        # Capture session before /logout clears it
        g._audit_actor = {
            "user_id": session.get("user_id"),
            "email": session.get("email"),
            "role": session.get("role"),
        }

    @app.after_request
    def _log_audited_request(response):
        try:
            event = _classify_audit_event(request.method, request.path, response.status_code)
            if event is None:
                return response

            action, status = event
            prior_actor = getattr(g, "_audit_actor", {}) or {}
            details = _collect_safe_request_details()

            actor_user_id = session.get("user_id") or prior_actor.get("user_id")
            actor_email = (
                session.get("email")
                or prior_actor.get("email")
                or session.get("pending_2fa_email")
                or details.get("email")
            )
            actor_role = session.get("role") or prior_actor.get("role")

            record_audit_event(
                action=action,
                status=status,
                http_method=request.method,
                path=request.path,
                status_code=response.status_code,
                actor_user_id=actor_user_id,
                actor_email=actor_email,
                actor_role=actor_role,
                ip_address=request.remote_addr,
                details=details,
            )
        except Exception:
            pass
        return response

    app._audit_hooks_registered = True


@audit_bp.route("/admin/audit-logs", methods=["GET"])
@_require_admin_audit
def view_audit_logs():
    filters = _parse_filters()
    conn = get_db_connection()
    try:
        logs = fetch_audit_logs(
            conn,
            action=filters["action"] or None,
            status=filters["status"] or None,
            role=filters["role"] or None,
            search=filters["search"] or None,
            limit=filters["limit"],
        )
        summary = get_audit_summary(conn)
        actions = list_audit_actions(conn)
    finally:
        conn.close()

    return render_template(
        "audit_logs.html",
        logs=logs,
        summary=summary,
        actions=actions,
        statuses=VALID_AUDIT_STATUSES,
        filters=filters,
        user_name=session.get("name"),
        role=session.get("role"),
    )


@audit_bp.route("/api/admin/audit-logs", methods=["GET"])
@_require_admin_audit
def api_audit_logs():
    filters = _parse_filters()
    conn = get_db_connection()
    try:
        logs = fetch_audit_logs(
            conn,
            action=filters["action"] or None,
            status=filters["status"] or None,
            role=filters["role"] or None,
            search=filters["search"] or None,
            limit=filters["limit"],
        )
        summary = get_audit_summary(conn)
    finally:
        conn.close()

    return jsonify({"logs": logs, "summary": summary, "filters": filters}), 200


@audit_bp.route("/admin/audit-logs/export", methods=["GET"])
@_require_admin_audit
def export_audit_logs_csv():
    filters = _parse_filters()
    conn = get_db_connection()
    try:
        logs = fetch_audit_logs(
            conn,
            action=filters["action"] or None,
            status=filters["status"] or None,
            role=filters["role"] or None,
            search=filters["search"] or None,
            limit=filters["limit"],
        )
    finally:
        conn.close()

    fields = (
        "logId",
        "timestamp",
        "action",
        "status",
        "actorUserId",
        "actorEmail",
        "actorRole",
        "httpMethod",
        "path",
        "statusCode",
        "ipAddress",
        "details",
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(fields)
    for row in logs:
        writer.writerow([_csv_cell(row.get(k)) for k in fields])

    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=audit_logs.csv"},
    )