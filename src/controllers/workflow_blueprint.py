"""
Flask Blueprint for Phase 5 Bonus Workflows:
- FR-27: Schedule Exception & Override Requests
- FR-28: Advisor-Student Reassignment & Workload View
"""

import sqlite3
import uuid
from datetime import datetime
from functools import wraps
from flask import Blueprint, jsonify, redirect, render_template, request, session, abort

from src.database.db import DatabaseConnection
from src.models.workflow_strategies import (
    AdvisorWorkloadBalancer,
    ExceptionEvaluator,
)

workflow_bp = Blueprint("workflows", __name__)

VALID_REQUEST_TYPES = (
    "CreditOverload",
    "PrerequisiteWaiver",
    "ClosedSectionOverride",
)


def _get_conn():
    conn = DatabaseConnection().get_connection()
    conn.row_factory = sqlite3.Row
    ensure_workflow_tables(conn)
    return conn


def ensure_workflow_tables(conn) -> None:
    """Create FR-27 & FR-28 tables if they do not yet exist (safe for existing DBs)."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS EXCEPTION_REQUESTS (
            requestId        VARCHAR(36) NOT NULL PRIMARY KEY,
            studentId        VARCHAR(20) NOT NULL,
            advisorId        VARCHAR(20),
            requestType      VARCHAR(30) NOT NULL CHECK (
                requestType IN ('CreditOverload', 'PrerequisiteWaiver', 'ClosedSectionOverride')
            ),
            courseCode       VARCHAR(15),
            requestedCredits INT,
            reason           TEXT NOT NULL,
            status           VARCHAR(20) NOT NULL DEFAULT 'Pending' CHECK (
                status IN ('Pending', 'Approved', 'Rejected')
            ),
            strategyUsed     VARCHAR(60),
            strategySummary  TEXT,
            decisionNote     TEXT,
            decidedBy        VARCHAR(36),
            createdAt        DATETIME NOT NULL,
            decidedAt        DATETIME,
            FOREIGN KEY (studentId) REFERENCES STUDENTS(studentId) ON DELETE CASCADE,
            FOREIGN KEY (advisorId) REFERENCES ACADEMIC_ADVISORS(advisorId) ON DELETE SET NULL,
            FOREIGN KEY (decidedBy) REFERENCES USERS(userId) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS ADVISOR_REASSIGNMENT_LOG (
            logId        VARCHAR(36) NOT NULL PRIMARY KEY,
            studentId    VARCHAR(20) NOT NULL,
            oldAdvisorId VARCHAR(20) NOT NULL,
            newAdvisorId VARCHAR(20) NOT NULL,
            reassignedBy VARCHAR(36) NOT NULL,
            reason       TEXT,
            reassignedAt DATETIME NOT NULL,
            FOREIGN KEY (studentId) REFERENCES STUDENTS(studentId) ON DELETE CASCADE,
            FOREIGN KEY (oldAdvisorId) REFERENCES ACADEMIC_ADVISORS(advisorId),
            FOREIGN KEY (newAdvisorId) REFERENCES ACADEMIC_ADVISORS(advisorId),
            FOREIGN KEY (reassignedBy) REFERENCES USERS(userId)
        );
        """
    )
    conn.commit()


def _require_roles(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required"}), 401
                return redirect("/login")
            if allowed_roles and session.get("role") not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Forbidden"}), 403
                abort(403)
            return view_func(*args, **kwargs)
        return wrapper
    return decorator


def _get_student_by_user(conn, user_id: str):
    row = conn.execute(
        """
        SELECT s.*, u.name AS studentName, u.email AS studentEmail
        FROM STUDENTS s
        JOIN USERS u ON u.userId = s.userId
        WHERE s.userId = ?
        """,
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def _get_advisor_by_user(conn, user_id: str):
    row = conn.execute(
        """
        SELECT a.*, u.name AS advisorName, u.email AS advisorEmail
        FROM ACADEMIC_ADVISORS a
        JOIN USERS u ON u.userId = a.userId
        WHERE a.userId = ?
        """,
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def _get_missing_prereqs(conn, student_id: str, course_code: str):
    if not course_code:
        return []
    prereq_rows = conn.execute(
        """
        SELECT requiredCourseCode
        FROM COURSE_PREREQUISITES
        WHERE courseCode = ? AND relationType = 'Prerequisite'
        """,
        (course_code,),
    ).fetchall()
    required = [r["requiredCourseCode"] for r in prereq_rows]
    if not required:
        return []
    passed_rows = conn.execute(
        """
        SELECT courseCode FROM ACADEMIC_RECORDS
        WHERE studentId = ? AND grade NOT IN ('F', 'W', 'I')
        """,
        (student_id,),
    ).fetchall()
    passed = {r["courseCode"] for r in passed_rows}
    return [c for c in required if c not in passed]


def _fetch_exception_requests(conn, role: str, user_id: str):
    base_query = """
        SELECT e.*,
               su.name AS studentName,
               au.name AS advisorName,
               du.name AS decidedByName
        FROM EXCEPTION_REQUESTS e
        JOIN STUDENTS s ON s.studentId = e.studentId
        JOIN USERS su ON su.userId = s.userId
        LEFT JOIN ACADEMIC_ADVISORS a ON a.advisorId = e.advisorId
        LEFT JOIN USERS au ON au.userId = a.userId
        LEFT JOIN USERS du ON du.userId = e.decidedBy
    """
    if role == "Student":
        student = _get_student_by_user(conn, user_id)
        if not student:
            return []
        rows = conn.execute(
            base_query + " WHERE e.studentId = ? ORDER BY e.createdAt DESC",
            (student["studentId"],),
        ).fetchall()
    elif role == "AcademicAdvisor":
        advisor = _get_advisor_by_user(conn, user_id)
        if not advisor:
            return []
        rows = conn.execute(
            base_query + " WHERE e.advisorId = ? ORDER BY e.createdAt DESC",
            (advisor["advisorId"],),
        ).fetchall()
    else:
        rows = conn.execute(base_query + " ORDER BY e.createdAt DESC").fetchall()
    return [dict(r) for r in rows]


def _create_exception_record(conn, student: dict, payload: dict):
    request_type = (payload.get("request_type") or "").strip()
    course_code = (payload.get("course_code") or "").strip().upper() or None
    raw_credits = payload.get("requested_credits")
    requested_credits = int(raw_credits) if str(raw_credits or "").strip().isdigit() else None
    reason = (payload.get("reason") or "").strip()

    if request_type not in VALID_REQUEST_TYPES:
        return None, "Invalid exception request type.", 400
    if not reason:
        return None, "A justification reason is required.", 400
    if request_type == "CreditOverload" and not requested_credits:
        return None, "Requested credit hours are required for a credit overload.", 400
    if request_type in ("PrerequisiteWaiver", "ClosedSectionOverride"):
        if not course_code:
            return None, "Course code is required for this exception type.", 400
        exists = conn.execute(
            "SELECT 1 FROM COURSES WHERE courseCode = ?", (course_code,)
        ).fetchone()
        if not exists:
            return None, f"Course '{course_code}' does not exist in the catalog.", 400

    missing_prereqs = (
        _get_missing_prereqs(conn, student["studentId"], course_code)
        if request_type == "PrerequisiteWaiver"
        else []
    )

    evaluator = ExceptionEvaluator.for_request_type(request_type)
    assessment = evaluator.evaluate(
        student,
        {
            "course_code": course_code,
            "requested_credits": requested_credits,
            "missing_prereqs": missing_prereqs,
        },
    )

    request_id = f"EXC-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO EXCEPTION_REQUESTS (
            requestId, studentId, advisorId, requestType, courseCode,
            requestedCredits, reason, status, strategyUsed, strategySummary,
            createdAt
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?)
        """,
        (
            request_id,
            student["studentId"],
            student["advisorId"],
            request_type,
            course_code,
            requested_credits,
            reason,
            assessment["strategy"],
            assessment["summary"],
            now,
        ),
    )
    conn.commit()
    return {
        "requestId": request_id,
        "status": "Pending",
        "assessment": assessment,
    }, None, 201


def _decide_exception_record(conn, request_id: str, role: str, user_id: str, decision: str, note: str):
    if decision not in ("Approved", "Rejected"):
        return None, "Decision must be 'Approved' or 'Rejected'.", 400
    if not note:
        return None, "A decision reason/note is required.", 400

    req_row = conn.execute(
        "SELECT * FROM EXCEPTION_REQUESTS WHERE requestId = ?",
        (request_id,),
    ).fetchone()
    if not req_row:
        return None, "Exception request not found.", 404

    if req_row["status"] != "Pending":
        return None, f"Request is already {req_row['status']}.", 400

    if role == "AcademicAdvisor":
        advisor = _get_advisor_by_user(conn, user_id)
        if not advisor or req_row["advisorId"] != advisor["advisorId"]:
            return None, "You can only decide requests for your assigned advisees.", 403

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        UPDATE EXCEPTION_REQUESTS
        SET status = ?, decisionNote = ?, decidedBy = ?, decidedAt = ?
        WHERE requestId = ?
        """,
        (decision, note, user_id, now, request_id),
    )
    conn.commit()
    return {
        "requestId": request_id,
        "status": decision,
        "decisionNote": note,
        "decidedAt": now,
    }, None, 200


def _fetch_advisor_workloads(conn, strategy_key: str = "weighted"):
    rows = conn.execute(
        """
        SELECT a.advisorId,
               u.name AS advisorName,
               u.email AS advisorEmail,
               a.department,
               (SELECT COUNT(*) FROM STUDENTS s WHERE s.advisorId = a.advisorId) AS student_count,
               (SELECT COUNT(*)
                  FROM SCHEDULES sc
                  JOIN STUDENTS s2 ON s2.studentId = sc.studentId
                 WHERE s2.advisorId = a.advisorId AND sc.status = 'Pending') AS pending_schedules,
               (SELECT COUNT(*)
                  FROM EXCEPTION_REQUESTS e
                 WHERE e.advisorId = a.advisorId AND e.status = 'Pending') AS pending_exceptions
        FROM ACADEMIC_ADVISORS a
        JOIN USERS u ON u.userId = a.userId
        ORDER BY a.advisorId
        """
    ).fetchall()
    raw_advisors = [dict(r) for r in rows]
    balancer = AdvisorWorkloadBalancer.from_key(strategy_key)
    ranked = balancer.rank_advisors(raw_advisors)
    recommended = balancer.recommend_advisor(raw_advisors)
    return ranked, recommended, balancer.strategy_name


def _reassign_student_advisor(conn, student_id: str, new_advisor_id: str, admin_user_id: str, reason: str):
    student = conn.execute(
        "SELECT studentId, advisorId FROM STUDENTS WHERE studentId = ?",
        (student_id,),
    ).fetchone()
    if not student:
        return None, f"Student '{student_id}' not found.", 404

    new_adv = conn.execute(
        "SELECT advisorId FROM ACADEMIC_ADVISORS WHERE advisorId = ?",
        (new_advisor_id,),
    ).fetchone()
    if not new_adv:
        return None, f"Advisor '{new_advisor_id}' not found.", 404

    old_advisor_id = student["advisorId"]
    if old_advisor_id == new_advisor_id:
        return None, "Student is already assigned to this advisor.", 400

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    log_id = f"REASG-{uuid.uuid4().hex[:8].upper()}"

    conn.execute(
        "UPDATE STUDENTS SET advisorId = ? WHERE studentId = ?",
        (new_advisor_id, student_id),
    )
    conn.execute(
        """
        UPDATE EXCEPTION_REQUESTS
        SET advisorId = ?
        WHERE studentId = ? AND status = 'Pending'
        """,
        (new_advisor_id, student_id),
    )
    conn.execute(
        """
        INSERT INTO ADVISOR_REASSIGNMENT_LOG (
            logId, studentId, oldAdvisorId, newAdvisorId, reassignedBy, reason, reassignedAt
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (log_id, student_id, old_advisor_id, new_advisor_id, admin_user_id, reason or "Workload balancing", now),
    )
    conn.commit()
    return {
        "logId": log_id,
        "studentId": student_id,
        "oldAdvisorId": old_advisor_id,
        "newAdvisorId": new_advisor_id,
        "reassignedAt": now,
    }, None, 200


# =============================================================================
# FR-27 Routes: Schedule Exception & Override Requests (HTML + JSON API)
# =============================================================================

@workflow_bp.route("/exceptions", methods=["GET"])
@_require_roles("Student", "AcademicAdvisor", "SystemAdmin")
def exceptions_page():
    role = session.get("role")
    user_id = session.get("user_id")
    message = request.args.get("message")
    error = request.args.get("error")

    conn = _get_conn()
    try:
        requests_list = _fetch_exception_requests(conn, role, user_id)
        courses = [
            dict(r)
            for r in conn.execute(
                "SELECT courseCode, courseName FROM COURSES ORDER BY courseCode"
            ).fetchall()
        ]
        student = _get_student_by_user(conn, user_id) if role == "Student" else None
    finally:
        conn.close()

    return render_template(
        "exceptions.html",
        requests_list=requests_list,
        courses=courses,
        student=student,
        role=role,
        user_name=session.get("name"),
        message=message,
        error=error,
    )


@workflow_bp.route("/exceptions/submit", methods=["POST"])
@_require_roles("Student")
def submit_exception_form():
    conn = _get_conn()
    try:
        student = _get_student_by_user(conn, session.get("user_id"))
        if not student:
            return redirect("/exceptions?error=Student+profile+not+found")
        result, err, _ = _create_exception_record(conn, student, request.form)
    finally:
        conn.close()

    if err:
        return redirect(f"/exceptions?error={err}")
    return redirect(f"/exceptions?message=Request+{result['requestId']}+submitted")


@workflow_bp.route("/exceptions/<request_id>/decide", methods=["POST"])
@_require_roles("AcademicAdvisor", "SystemAdmin")
def decide_exception_form(request_id):
    decision = (request.form.get("decision") or "").strip()
    note = (request.form.get("decision_note") or "").strip()
    conn = _get_conn()
    try:
        result, err, _ = _decide_exception_record(
            conn, request_id, session.get("role"), session.get("user_id"), decision, note
        )
    finally:
        conn.close()

    if err:
        return redirect(f"/exceptions?error={err}")
    return redirect(f"/exceptions?message=Request+{result['requestId']}+{result['status']}")


@workflow_bp.route("/api/exceptions", methods=["GET", "POST"])
@_require_roles("Student", "AcademicAdvisor", "SystemAdmin")
def api_exceptions():
    role = session.get("role")
    user_id = session.get("user_id")
    conn = _get_conn()
    try:
        if request.method == "GET":
            return jsonify({"exceptions": _fetch_exception_requests(conn, role, user_id)}), 200

        if role != "Student":
            return jsonify({"error": "Only students can submit exception requests."}), 403
        student = _get_student_by_user(conn, user_id)
        if not student:
            return jsonify({"error": "Student profile not found."}), 404
        payload = request.get_json(silent=True) or request.form
        result, err, status = _create_exception_record(conn, student, payload)
        if err:
            return jsonify({"error": err}), status
        return jsonify(result), status
    finally:
        conn.close()


@workflow_bp.route("/api/exceptions/<request_id>/decide", methods=["POST"])
@_require_roles("AcademicAdvisor", "SystemAdmin")
def api_decide_exception(request_id):
    payload = request.get_json(silent=True) or request.form
    decision = (payload.get("decision") or "").strip()
    note = (payload.get("decision_note") or "").strip()
    conn = _get_conn()
    try:
        result, err, status = _decide_exception_record(
            conn, request_id, session.get("role"), session.get("user_id"), decision, note
        )
        if err:
            return jsonify({"error": err}), status
        return jsonify(result), status
    finally:
        conn.close()


# =============================================================================
# FR-28 Routes: Advisor-Student Reassignment & Workload View (HTML + JSON API)
# =============================================================================

@workflow_bp.route("/admin/advisors/workload", methods=["GET"])
@_require_roles("SystemAdmin", "AcademicAdvisor")
def advisor_workload_page():
    strategy_key = request.args.get("strategy", "weighted")
    message = request.args.get("message")
    error = request.args.get("error")

    conn = _get_conn()
    try:
        advisors, recommended, strategy_name = _fetch_advisor_workloads(conn, strategy_key)
        students = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.studentId, u.name AS studentName, s.major, s.semester,
                       s.advisorId, au.name AS advisorName
                FROM STUDENTS s
                JOIN USERS u ON u.userId = s.userId
                JOIN ACADEMIC_ADVISORS a ON a.advisorId = s.advisorId
                JOIN USERS au ON au.userId = a.userId
                ORDER BY s.studentId
                """
            ).fetchall()
        ]
        history = [
            dict(r)
            for r in conn.execute(
                """
                SELECT l.*, su.name AS studentName,
                       oa.name AS oldAdvisorName, na.name AS newAdvisorName,
                       admin_u.name AS reassignedByName
                FROM ADVISOR_REASSIGNMENT_LOG l
                JOIN STUDENTS s ON s.studentId = l.studentId
                JOIN USERS su ON su.userId = s.userId
                JOIN ACADEMIC_ADVISORS a1 ON a1.advisorId = l.oldAdvisorId
                JOIN USERS oa ON oa.userId = a1.userId
                JOIN ACADEMIC_ADVISORS a2 ON a2.advisorId = l.newAdvisorId
                JOIN USERS na ON na.userId = a2.userId
                JOIN USERS admin_u ON admin_u.userId = l.reassignedBy
                ORDER BY l.reassignedAt DESC
                LIMIT 20
                """
            ).fetchall()
        ]
    finally:
        conn.close()

    return render_template(
        "advisor_workload.html",
        advisors=advisors,
        recommended=recommended,
        strategy_key=strategy_key,
        strategy_name=strategy_name,
        students=students,
        history=history,
        role=session.get("role"),
        user_name=session.get("name"),
        message=message,
        error=error,
    )


@workflow_bp.route("/admin/advisors/reassign", methods=["POST"])
@_require_roles("SystemAdmin")
def reassign_advisor_form():
    student_id = (request.form.get("student_id") or "").strip()
    new_advisor_id = (request.form.get("new_advisor_id") or "").strip()
    reason = (request.form.get("reason") or "").strip()

    conn = _get_conn()
    try:
        result, err, _ = _reassign_student_advisor(
            conn, student_id, new_advisor_id, session.get("user_id"), reason
        )
    finally:
        conn.close()

    if err:
        return redirect(f"/admin/advisors/workload?error={err}")
    return redirect(
        f"/admin/advisors/workload?message=Reassigned+{result['studentId']}+to+{result['newAdvisorId']}"
    )


@workflow_bp.route("/api/advisors/workload", methods=["GET"])
@_require_roles("SystemAdmin", "AcademicAdvisor")
def api_advisor_workload():
    strategy_key = request.args.get("strategy", "weighted")
    conn = _get_conn()
    try:
        advisors, recommended, strategy_name = _fetch_advisor_workloads(conn, strategy_key)
    finally:
        conn.close()
    return jsonify(
        {
            "strategy": strategy_name,
            "recommended_advisor": recommended,
            "advisors": advisors,
        }
    ), 200


@workflow_bp.route("/api/advisors/reassign", methods=["POST"])
@_require_roles("SystemAdmin")
def api_reassign_advisor():
    payload = request.get_json(silent=True) or request.form
    student_id = (payload.get("student_id") or "").strip()
    new_advisor_id = (payload.get("new_advisor_id") or "").strip()
    reason = (payload.get("reason") or "").strip()

    conn = _get_conn()
    try:
        result, err, status = _reassign_student_advisor(
            conn, student_id, new_advisor_id, session.get("user_id"), reason
        )
        if err:
            return jsonify({"error": err}), status
        return jsonify(result), status
    finally:
        conn.close()