import os
from flask import session, redirect, url_for
from src.database.db import get_db_connection
from src.models.track1_models import User, Course

ADMIN_2FA_CODE = os.environ.get("ADMIN_2FA_CODE", "246810")
MAX_FAILED_ATTEMPTS = 3


class AuthController:
    @staticmethod
    def verify_credentials(email, password):
        user = User.get_by_email(email or "")
        if not user:
            return None
        if user.password != (password or ""):
            return None
        return user

    @staticmethod
    def _populate_role_ids(user_id, role):
        conn = get_db_connection()
        try:
            if role == "Student":
                row = conn.execute(
                    "SELECT studentId FROM STUDENTS WHERE userId = ?", (user_id,)
                ).fetchone()
                if row:
                    session["studentId"] = row["studentId"]
            elif role == "AcademicAdvisor":
                row = conn.execute(
                    "SELECT advisorId FROM ACADEMIC_ADVISORS WHERE userId = ?", (user_id,)
                ).fetchone()
                if row:
                    session["advisorId"] = row["advisorId"]
        finally:
            conn.close()

    @staticmethod
    def create_session(user):
        session.clear()
        session["user_id"] = user.user_id
        session["name"] = user.name
        session["email"] = user.email
        session["role"] = user.role
        session["extra"] = user.extra_info
        AuthController._populate_role_ids(user.user_id, user.role)
        session.pop("failed_attempts", None)
        session.pop("pending_2fa_email", None)

    @staticmethod
    def redirect_by_role(role=None):
        active_role = role or session.get("role")
        if active_role == "SystemAdmin":
            return redirect(url_for("admin_home"))
        if active_role == "AcademicAdvisor":
            return redirect(url_for("advisor.advisor_view"))
        return redirect(url_for("catalog"))

    @staticmethod
    def authenticate(email, password, two_fa_code=""):
        failed = session.get("failed_attempts", 0)
        if failed >= MAX_FAILED_ATTEMPTS:
            return False, f"Account temporarily locked after {MAX_FAILED_ATTEMPTS} failed login attempts."

        pending_email = session.get("pending_2fa_email")
        if pending_email:
            user = User.get_by_email(pending_email)
            if not user:
                session.pop("pending_2fa_email", None)
                return False, "2FA session expired. Please sign in again."
            if (two_fa_code or "").strip() == ADMIN_2FA_CODE:
                AuthController.create_session(user)
                return True, "2FA verified. Login successful."
            failed += 1
            session["failed_attempts"] = failed
            remaining = max(0, MAX_FAILED_ATTEMPTS - failed)
            return False, f"Invalid 2FA code. Remaining attempts: {remaining}"

        user = AuthController.verify_credentials(email, password)
        if not user:
            failed += 1
            session["failed_attempts"] = failed
            remaining = max(0, MAX_FAILED_ATTEMPTS - failed)
            return False, f"Invalid email or password. Remaining attempts: {remaining}"

        if user.role == "SystemAdmin":
            if not (two_fa_code or "").strip():
                session["pending_2fa_email"] = user.email
                return False, "Admin 2FA code required."
            if (two_fa_code or "").strip() != ADMIN_2FA_CODE:
                failed += 1
                session["failed_attempts"] = failed
                remaining = max(0, MAX_FAILED_ATTEMPTS - failed)
                return False, f"Invalid 2FA code. Remaining attempts: {remaining}"

        AuthController.create_session(user)
        return True, "Login successful."


class CatalogController:
    @staticmethod
    def search_courses(criteria):
        return Course.search(
            course_code=criteria.get("course_code", ""),
            course_name=criteria.get("course_name", ""),
            department=criteria.get("department", ""),
            instructor=criteria.get("instructor", ""),
            no_thursday=bool(criteria.get("no_thursday", False)),
        )