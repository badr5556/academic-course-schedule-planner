import hmac
import os
import sqlite3
import uuid
from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from src.controllers import track1_controller
from src.models.audit_logger import record_audit_event
from src.models.notification_service import create_notification
from src.repositories.user_repository import UserRepository

# Blueprint for FR-25: Admin User Account Management (Students & Academic Advisors)
user_mgmt_bp = Blueprint("user_mgmt", __name__)
user_repo = UserRepository()


# ---------------- Helper Functions ----------------

def _get_payload():
    # Read request body from JSON for API calls, or form data for HTML forms
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form


def _extract_2fa_code(data):
    # Accept 2FA code from the body/form field or from the X-Admin-2FA header
    return (data.get("two_fa_code") or request.headers.get("X-Admin-2FA") or "").strip()


def _verify_admin_2fa(submitted_code):
    # Compare submitted 2FA code against env var (or default from track1_controller) safely
    expected = os.environ.get("ADMIN_2FA_CODE", track1_controller.ADMIN_2FA_CODE).strip()
    if not submitted_code or not expected:
        return False
    return hmac.compare_digest(submitted_code, expected)


def _is_valid_email(email):
    # Basic email format and length check matching the USERS.email column limit
    return bool(email and "@" in email and "." in email.split("@")[-1] and len(email) <= 120)


def _audit(action, status, status_code, details=None):
    # Log every user-management action (and denials/failures) into FR-26 AUDIT_LOGS
    record_audit_event(
        action=action,
        status=status,
        http_method=request.method,
        path=request.path,
        status_code=status_code,
        actor_user_id=session.get("user_id"),
        actor_email=session.get("email"),
        actor_role=session.get("role"),
        ip_address=request.remote_addr,
        details=details or {},
    )


def _guard_admin(is_api=False):
    # Enforce authentication and SystemAdmin role; return 401/403 JSON for APIs or redirect/abort for web
    if not session.get("user_id"):
        if is_api:
            return jsonify({"error": "Authentication required."}), 401
        return redirect(url_for("auth.login"))
    if session.get("role") != "SystemAdmin":
        _audit("ADMIN_USER_ACCESS_DENIED", "DENIED", 403, {"reason": "SystemAdmin role required"})
        if is_api:
            return jsonify({"error": "Forbidden: SystemAdmin role required."}), 403
        abort(403)
    return None


def _check_2fa_or_deny(action, data, details=None):
    # Require a valid 2FA code on every add, edit, and delete action; log denied attempts
    code = _extract_2fa_code(data)
    if _verify_admin_2fa(code):
        return None
    err_details = dict(details or {})
    err_details["reason"] = "Invalid or missing Admin 2FA code"
    _audit(action, "DENIED", 403, err_details)
    return False, "Invalid or missing Admin 2FA code.", 403


# ---------------- Input Parsing & Validation ----------------

def _parse_student_fields(data, require_password=True):
    # Clean and validate all student fields against database CHECK constraints
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    advisor_id = (data.get("advisorId") or "").strip().upper()
    major = (data.get("major") or "").strip()

    if not name or len(name) > 100:
        return None, "Name is required (max 100 characters)."
    if not _is_valid_email(email):
        return None, "A valid email address is required."
    if require_password and (len(password) < 6 or len(password) > 255):
        return None, "Password must be between 6 and 255 characters."
    if not require_password and password and (len(password) < 6 or len(password) > 255):
        return None, "New password must be between 6 and 255 characters."
    if not advisor_id:
        return None, "Assigned advisor is required."
    if not major or len(major) > 50:
        return None, "Major is required (max 50 characters)."

    # Validate semester is within 1..8
    try:
        semester = int(data.get("semester"))
        if semester < 1 or semester > 8:
            return None, "Semester must be between 1 and 8."
    except (TypeError, ValueError):
        return None, "Semester must be an integer between 1 and 8."

    # Validate GPA and CGPA are numbers between 0.00 and 4.00
    try:
        gpa = round(float(data.get("gpa", 0.0)), 2)
        cgpa = round(float(data.get("cgpa", 0.0)), 2)
        if not (0.0 <= gpa <= 4.0 and 0.0 <= cgpa <= 4.0):
            return None, "GPA and CGPA must be between 0.00 and 4.00."
    except (TypeError, ValueError):
        return None, "GPA and CGPA must be valid numbers between 0.00 and 4.00."

    # Validate completed credits is non-negative
    try:
        completed_credits = int(data.get("completedCredits", 0))
        if completed_credits < 0:
            return None, "Completed credits cannot be negative."
    except (TypeError, ValueError):
        return None, "Completed credits must be a non-negative integer."

    return {
        "name": name,
        "email": email,
        "password": password if password else None,
        "advisorId": advisor_id,
        "major": major,
        "semester": semester,
        "gpa": gpa,
        "cgpa": cgpa,
        "completedCredits": completed_credits,
    }, None


def _parse_advisor_fields(data, require_password=True):
    # Clean and validate all academic advisor fields against schema limits
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    department = (data.get("department") or "").strip()

    if not name or len(name) > 100:
        return None, "Name is required (max 100 characters)."
    if not _is_valid_email(email):
        return None, "A valid email address is required."
    if require_password and (len(password) < 6 or len(password) > 255):
        return None, "Password must be between 6 and 255 characters."
    if not require_password and password and (len(password) < 6 or len(password) > 255):
        return None, "New password must be between 6 and 255 characters."
    if not department or len(department) > 50:
        return None, "Department is required (max 50 characters)."

    return {
        "name": name,
        "email": email,
        "password": password if password else None,
        "department": department,
    }, None


# ---------------- Shared CRUD Actions (Used by Web & API Routes) ----------------

def _add_student_action(data):
    student_id = (data.get("studentId") or "").strip().upper()
    denied = _check_2fa_or_deny("ADMIN_STUDENT_ADD", data, {"studentId": student_id, "email": data.get("email")})
    if denied:
        return denied

    if not student_id or len(student_id) > 20:
        _audit("ADMIN_STUDENT_ADD", "FAILURE", 400, {"studentId": student_id, "reason": "Invalid studentId"})
        return False, "Student ID is required (max 20 characters).", 400

    fields, err = _parse_student_fields(data, require_password=True)
    if err:
        _audit("ADMIN_STUDENT_ADD", "FAILURE", 400, {"studentId": student_id, "email": data.get("email"), "reason": err})
        return False, err, 400

    # Check duplicate student ID and email before inserting
    if user_repo.student_id_exists(student_id):
        msg = f"Student ID {student_id} already exists."
        _audit("ADMIN_STUDENT_ADD", "FAILURE", 409, {"studentId": student_id, "reason": msg})
        return False, msg, 409

    if user_repo.email_exists(fields["email"]):
        msg = f"Email {fields['email']} is already in use."
        _audit("ADMIN_STUDENT_ADD", "FAILURE", 409, {"studentId": student_id, "email": fields["email"], "reason": msg})
        return False, msg, 409

    # Confirm the selected advisor exists so the foreign key succeeds
    advisor = user_repo.get_advisor(fields["advisorId"])
    if not advisor:
        msg = f"Advisor {fields['advisorId']} does not exist."
        _audit("ADMIN_STUDENT_ADD", "FAILURE", 400, {"studentId": student_id, "advisorId": fields["advisorId"], "reason": msg})
        return False, msg, 400

    user_id = str(uuid.uuid4())
    try:
        user_repo.create_student(
            user_id=user_id,
            student_id=student_id,
            name=fields["name"],
            email=fields["email"],
            password=fields["password"],
            advisor_id=fields["advisorId"],
            major=fields["major"],
            semester=fields["semester"],
            gpa=fields["gpa"],
            cgpa=fields["cgpa"],
            completed_credits=fields["completedCredits"],
        )
    except sqlite3.IntegrityError:
        msg = "Student ID or email already exists."
        _audit("ADMIN_STUDENT_ADD", "FAILURE", 409, {"studentId": student_id, "email": fields["email"], "reason": msg})
        return False, msg, 409

    # Record success audit entry and send welcome/assignment notifications (FR-29)
    _audit(
        "ADMIN_STUDENT_ADD",
        "SUCCESS",
        201,
        {"studentId": student_id, "email": fields["email"], "advisorId": fields["advisorId"]},
    )
    create_notification(
        user_id=user_id,
        category="System",
        title="Welcome to Academic Planner",
        message=f"Your student account ({student_id}) has been created and assigned to {advisor['name']}.",
        related_entity_id=student_id,
    )
    create_notification(
        user_id=advisor["userId"],
        category="Advisor",
        title="New Student Assigned",
        message=f"{fields['name']} ({student_id}) has been assigned to you.",
        related_entity_id=student_id,
    )
    return True, f"Student {student_id} ({fields['name']}) added successfully.", 201


def _edit_student_action(student_id, data):
    sid = (student_id or "").strip().upper()
    denied = _check_2fa_or_deny("ADMIN_STUDENT_EDIT", data, {"studentId": sid})
    if denied:
        return denied

    existing = user_repo.get_student(sid)
    if not existing:
        msg = f"Student {sid} not found."
        _audit("ADMIN_STUDENT_EDIT", "FAILURE", 404, {"studentId": sid, "reason": msg})
        return False, msg, 404

    fields, err = _parse_student_fields(data, require_password=False)
    if err:
        _audit("ADMIN_STUDENT_EDIT", "FAILURE", 400, {"studentId": sid, "reason": err})
        return False, err, 400

    # Ensure updated email does not collide with another user
    if user_repo.email_exists(fields["email"], exclude_user_id=existing["userId"]):
        msg = f"Email {fields['email']} is already in use."
        _audit("ADMIN_STUDENT_EDIT", "FAILURE", 409, {"studentId": sid, "email": fields["email"], "reason": msg})
        return False, msg, 409

    new_advisor = user_repo.get_advisor(fields["advisorId"])
    if not new_advisor:
        msg = f"Advisor {fields['advisorId']} does not exist."
        _audit("ADMIN_STUDENT_EDIT", "FAILURE", 400, {"studentId": sid, "advisorId": fields["advisorId"], "reason": msg})
        return False, msg, 400

    try:
        user_repo.update_student(
            student_id=sid,
            user_id=existing["userId"],
            name=fields["name"],
            email=fields["email"],
            advisor_id=fields["advisorId"],
            major=fields["major"],
            semester=fields["semester"],
            gpa=fields["gpa"],
            cgpa=fields["cgpa"],
            completed_credits=fields["completedCredits"],
            password=fields["password"],
        )
    except sqlite3.IntegrityError:
        msg = "Email is already in use by another user."
        _audit("ADMIN_STUDENT_EDIT", "FAILURE", 409, {"studentId": sid, "email": fields["email"], "reason": msg})
        return False, msg, 409

    audit_details = {"studentId": sid, "email": fields["email"], "advisorId": existing["advisorId"]}
    # If advisor changed, notify student, old advisor, and new advisor
    if existing["advisorId"] != fields["advisorId"]:
        audit_details["newAdvisorId"] = fields["advisorId"]
        create_notification(
            user_id=existing["userId"],
            category="Advisor",
            title="Academic Advisor Updated",
            message=f"Your advisor has been updated to {new_advisor['name']} ({new_advisor['advisorId']}).",
            related_entity_id=sid,
        )
        if existing["advisorUserId"]:
            create_notification(
                user_id=existing["advisorUserId"],
                category="Advisor",
                title="Student Reassigned",
                message=f"{fields['name']} ({sid}) has been reassigned to {new_advisor['name']}.",
                related_entity_id=sid,
            )
        create_notification(
            user_id=new_advisor["userId"],
            category="Advisor",
            title="New Student Assigned",
            message=f"{fields['name']} ({sid}) has been assigned to you.",
            related_entity_id=sid,
        )

    _audit("ADMIN_STUDENT_EDIT", "SUCCESS", 200, audit_details)
    return True, f"Student {sid} updated successfully.", 200


def _delete_student_action(student_id, data):
    sid = (student_id or "").strip().upper()
    denied = _check_2fa_or_deny("ADMIN_STUDENT_DELETE", data, {"studentId": sid})
    if denied:
        return denied

    existing = user_repo.get_student(sid)
    if not existing:
        msg = f"Student {sid} not found."
        _audit("ADMIN_STUDENT_DELETE", "FAILURE", 404, {"studentId": sid, "reason": msg})
        return False, msg, 404

    deleted = user_repo.delete_student(sid)
    if deleted == 0:
        msg = f"Student {sid} could not be deleted."
        _audit("ADMIN_STUDENT_DELETE", "FAILURE", 404, {"studentId": sid, "reason": msg})
        return False, msg, 404

    _audit("ADMIN_STUDENT_DELETE", "SUCCESS", 200, {"studentId": sid, "email": existing["email"]})
    return True, f"Student {sid} ({existing['name']}) deleted successfully.", 200


def _add_advisor_action(data):
    advisor_id = (data.get("advisorId") or "").strip().upper()
    denied = _check_2fa_or_deny("ADMIN_ADVISOR_ADD", data, {"advisorId": advisor_id, "email": data.get("email")})
    if denied:
        return denied

    if not advisor_id or len(advisor_id) > 20:
        _audit("ADMIN_ADVISOR_ADD", "FAILURE", 400, {"advisorId": advisor_id, "reason": "Invalid advisorId"})
        return False, "Advisor ID is required (max 20 characters).", 400

    fields, err = _parse_advisor_fields(data, require_password=True)
    if err:
        _audit("ADMIN_ADVISOR_ADD", "FAILURE", 400, {"advisorId": advisor_id, "email": data.get("email"), "reason": err})
        return False, err, 400

    if user_repo.advisor_id_exists(advisor_id):
        msg = f"Advisor ID {advisor_id} already exists."
        _audit("ADMIN_ADVISOR_ADD", "FAILURE", 409, {"advisorId": advisor_id, "reason": msg})
        return False, msg, 409

    if user_repo.email_exists(fields["email"]):
        msg = f"Email {fields['email']} is already in use."
        _audit("ADMIN_ADVISOR_ADD", "FAILURE", 409, {"advisorId": advisor_id, "email": fields["email"], "reason": msg})
        return False, msg, 409

    user_id = str(uuid.uuid4())
    try:
        user_repo.create_advisor(
            user_id=user_id,
            advisor_id=advisor_id,
            name=fields["name"],
            email=fields["email"],
            password=fields["password"],
            department=fields["department"],
        )
    except sqlite3.IntegrityError:
        msg = "Advisor ID or email already exists."
        _audit("ADMIN_ADVISOR_ADD", "FAILURE", 409, {"advisorId": advisor_id, "email": fields["email"], "reason": msg})
        return False, msg, 409

    _audit("ADMIN_ADVISOR_ADD", "SUCCESS", 201, {"advisorId": advisor_id, "email": fields["email"]})
    create_notification(
        user_id=user_id,
        category="System",
        title="Welcome to Academic Planner",
        message=f"Your Academic Advisor account ({advisor_id}) is now active.",
        related_entity_id=advisor_id,
    )
    return True, f"Advisor {advisor_id} ({fields['name']}) added successfully.", 201


def _edit_advisor_action(advisor_id, data):
    aid = (advisor_id or "").strip().upper()
    denied = _check_2fa_or_deny("ADMIN_ADVISOR_EDIT", data, {"advisorId": aid})
    if denied:
        return denied

    existing = user_repo.get_advisor(aid)
    if not existing:
        msg = f"Advisor {aid} not found."
        _audit("ADMIN_ADVISOR_EDIT", "FAILURE", 404, {"advisorId": aid, "reason": msg})
        return False, msg, 404

    fields, err = _parse_advisor_fields(data, require_password=False)
    if err:
        _audit("ADMIN_ADVISOR_EDIT", "FAILURE", 400, {"advisorId": aid, "reason": err})
        return False, err, 400

    if user_repo.email_exists(fields["email"], exclude_user_id=existing["userId"]):
        msg = f"Email {fields['email']} is already in use."
        _audit("ADMIN_ADVISOR_EDIT", "FAILURE", 409, {"advisorId": aid, "email": fields["email"], "reason": msg})
        return False, msg, 409

    try:
        user_repo.update_advisor(
            advisor_id=aid,
            user_id=existing["userId"],
            name=fields["name"],
            email=fields["email"],
            department=fields["department"],
            password=fields["password"],
        )
    except sqlite3.IntegrityError:
        msg = "Email is already in use by another user."
        _audit("ADMIN_ADVISOR_EDIT", "FAILURE", 409, {"advisorId": aid, "email": fields["email"], "reason": msg})
        return False, msg, 409

    _audit("ADMIN_ADVISOR_EDIT", "SUCCESS", 200, {"advisorId": aid, "email": fields["email"]})
    return True, f"Advisor {aid} updated successfully.", 200


def _delete_advisor_action(advisor_id, data):
    aid = (advisor_id or "").strip().upper()
    denied = _check_2fa_or_deny("ADMIN_ADVISOR_DELETE", data, {"advisorId": aid})
    if denied:
        return denied

    existing = user_repo.get_advisor(aid)
    if not existing:
        msg = f"Advisor {aid} not found."
        _audit("ADMIN_ADVISOR_DELETE", "FAILURE", 404, {"advisorId": aid, "reason": msg})
        return False, msg, 404

    # Block deletion while students are still assigned to this advisor
    assigned_count = user_repo.count_advisor_students(aid)
    if assigned_count > 0:
        msg = f"Cannot delete advisor {aid}: {assigned_count} student(s) are still assigned. Reassign them first."
        _audit("ADMIN_ADVISOR_DELETE", "FAILURE", 409, {"advisorId": aid, "reason": msg})
        return False, msg, 409

    # Block deletion if reassignment log history references this advisor
    log_refs = user_repo.count_advisor_reassignment_refs(aid, existing["userId"])
    if log_refs > 0:
        msg = f"Cannot delete advisor {aid}: referenced in advisor reassignment history."
        _audit("ADMIN_ADVISOR_DELETE", "FAILURE", 409, {"advisorId": aid, "reason": msg})
        return False, msg, 409

    deleted = user_repo.delete_advisor(aid)
    if deleted == 0:
        msg = f"Advisor {aid} could not be deleted."
        _audit("ADMIN_ADVISOR_DELETE", "FAILURE", 404, {"advisorId": aid, "reason": msg})
        return False, msg, 404

    _audit("ADMIN_ADVISOR_DELETE", "SUCCESS", 200, {"advisorId": aid, "email": existing["email"]})
    return True, f"Advisor {aid} ({existing['name']}) deleted successfully.", 200


# ---------------- Web Routes ----------------

@user_mgmt_bp.route("/admin/users", methods=["GET"])
def users_home():
    # Render the main Student & Advisor management page for SystemAdmin
    guard = _guard_admin(is_api=False)
    if guard is not None:
        return guard
    students = user_repo.list_students()
    advisors = user_repo.list_advisors()
    avg_cgpa = (
        round(sum(float(s["cgpa"]) for s in students) / len(students), 2)
        if students
        else 0.0
    )
    return render_template(
        "admin_users.html",
        students=students,
        advisors=advisors,
        avg_cgpa=avg_cgpa,
    )


@user_mgmt_bp.route("/admin/users/students/add", methods=["POST"])
def add_student():
    # Handle Add Student HTML form submission
    guard = _guard_admin(is_api=False)
    if guard is not None:
        return guard
    ok, msg, _ = _add_student_action(request.form)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("user_mgmt.users_home"))


@user_mgmt_bp.route("/admin/users/students/<student_id>/edit", methods=["POST"])
def edit_student(student_id):
    # Handle Edit Student HTML form submission
    guard = _guard_admin(is_api=False)
    if guard is not None:
        return guard
    ok, msg, _ = _edit_student_action(student_id, request.form)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("user_mgmt.users_home"))


@user_mgmt_bp.route("/admin/users/students/<student_id>/delete", methods=["POST"])
def delete_student(student_id):
    # Handle Delete Student HTML form submission
    guard = _guard_admin(is_api=False)
    if guard is not None:
        return guard
    ok, msg, _ = _delete_student_action(student_id, request.form)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("user_mgmt.users_home"))


@user_mgmt_bp.route("/admin/users/advisors/add", methods=["POST"])
def add_advisor():
    # Handle Add Advisor HTML form submission
    guard = _guard_admin(is_api=False)
    if guard is not None:
        return guard
    ok, msg, _ = _add_advisor_action(request.form)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("user_mgmt.users_home"))


@user_mgmt_bp.route("/admin/users/advisors/<advisor_id>/edit", methods=["POST"])
def edit_advisor(advisor_id):
    # Handle Edit Advisor HTML form submission
    guard = _guard_admin(is_api=False)
    if guard is not None:
        return guard
    ok, msg, _ = _edit_advisor_action(advisor_id, request.form)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("user_mgmt.users_home"))


@user_mgmt_bp.route("/admin/users/advisors/<advisor_id>/delete", methods=["POST"])
def delete_advisor(advisor_id):
    # Handle Delete Advisor HTML form submission
    guard = _guard_admin(is_api=False)
    if guard is not None:
        return guard
    ok, msg, _ = _delete_advisor_action(advisor_id, request.form)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("user_mgmt.users_home"))


# ---------------- JSON API Routes ----------------

@user_mgmt_bp.route("/api/admin/users", methods=["GET"])
def api_list_users():
    # Return all students and advisors as JSON (passwords are never selected or returned)
    guard = _guard_admin(is_api=True)
    if guard is not None:
        return guard
    return jsonify(
        {
            "students": [dict(s) for s in user_repo.list_students()],
            "advisors": [dict(a) for a in user_repo.list_advisors()],
        }
    )


@user_mgmt_bp.route("/api/admin/users/students", methods=["POST"])
def api_add_student():
    # API endpoint to create a student account (2FA required)
    guard = _guard_admin(is_api=True)
    if guard is not None:
        return guard
    ok, msg, status_code = _add_student_action(_get_payload())
    return jsonify({"ok": ok, "message" if ok else "error": msg}), status_code


@user_mgmt_bp.route("/api/admin/users/students/<student_id>", methods=["PUT", "PATCH"])
def api_edit_student(student_id):
    # API endpoint to update a student account (2FA required)
    guard = _guard_admin(is_api=True)
    if guard is not None:
        return guard
    ok, msg, status_code = _edit_student_action(student_id, _get_payload())
    return jsonify({"ok": ok, "message" if ok else "error": msg}), status_code


@user_mgmt_bp.route("/api/admin/users/students/<student_id>", methods=["DELETE"])
def api_delete_student(student_id):
    # API endpoint to delete a student account (2FA required)
    guard = _guard_admin(is_api=True)
    if guard is not None:
        return guard
    ok, msg, status_code = _delete_student_action(student_id, _get_payload())
    return jsonify({"ok": ok, "message" if ok else "error": msg}), status_code


@user_mgmt_bp.route("/api/admin/users/advisors", methods=["POST"])
def api_add_advisor():
    # API endpoint to create an advisor account (2FA required)
    guard = _guard_admin(is_api=True)
    if guard is not None:
        return guard
    ok, msg, status_code = _add_advisor_action(_get_payload())
    return jsonify({"ok": ok, "message" if ok else "error": msg}), status_code


@user_mgmt_bp.route("/api/admin/users/advisors/<advisor_id>", methods=["PUT", "PATCH"])
def api_edit_advisor(advisor_id):
    # API endpoint to update an advisor account (2FA required)
    guard = _guard_admin(is_api=True)
    if guard is not None:
        return guard
    ok, msg, status_code = _edit_advisor_action(advisor_id, _get_payload())
    return jsonify({"ok": ok, "message" if ok else "error": msg}), status_code


@user_mgmt_bp.route("/api/admin/users/advisors/<advisor_id>", methods=["DELETE"])
def api_delete_advisor(advisor_id):
    # API endpoint to delete an advisor account (2FA required)
    guard = _guard_admin(is_api=True)
    if guard is not None:
        return guard
    ok, msg, status_code = _delete_advisor_action(advisor_id, _get_payload())
    return jsonify({"ok": ok, "message" if ok else "error": msg}), status_code