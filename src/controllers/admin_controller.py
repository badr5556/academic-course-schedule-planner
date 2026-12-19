import re
from flask import render_template, request, redirect, url_for, flash, session, abort
from src.database.db import get_db_connection


class AdminController:
    @staticmethod
    def _parse_days(days_str):
        """Normalize a days string like 'Sun/Tue' or 'Mon, Wed' into a set of tokens."""
        tokens = re.split(r"[/,\s]+", (days_str or "").strip().lower())
        return {t for t in tokens if t}

    @staticmethod
    def _to_minutes(time_str):
        """Convert '10:00' or '01:30 PM' to minutes from midnight, or None if unparseable."""
        match = re.match(r"^\s*(\d{1,2}):(\d{2})\s*(am|pm)?\s*$", time_str, re.IGNORECASE)
        if not match:
            return None
        hour = int(match.group(1))
        minute = int(match.group(2))
        meridiem = (match.group(3) or "").lower()
        if meridiem == "pm" and hour != 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        return hour * 60 + minute

    @classmethod
    def _times_overlap(cls, slot_a, slot_b):
        """Check whether two timeSlot strings overlap."""
        a = (slot_a or "").strip()
        b = (slot_b or "").strip()
        if not a or not b:
            return False
        if a.lower() == b.lower():
            return True

        parts_a = re.split(r"\s*[-–]\s*", a)
        parts_b = re.split(r"\s*[-–]\s*", b)
        if len(parts_a) == 2 and len(parts_b) == 2:
            start_a, end_a = cls._to_minutes(parts_a[0]), cls._to_minutes(parts_a[1])
            start_b, end_b = cls._to_minutes(parts_b[0]), cls._to_minutes(parts_b[1])
            if None not in (start_a, end_a, start_b, end_b):
                return start_a < end_b and start_b < end_a
        return False

    @classmethod
    def check_section_conflicts(cls, days, time_slot, room, instructor, exclude_section_id=None):
        """Prevent instructor double-booking and room time clashes."""
        new_days = cls._parse_days(days)
        conn = get_db_connection()
        try:
            rows = conn.execute(
                "SELECT sectionId, courseCode, days, timeSlot, room, instructor FROM COURSE_SECTIONS"
            ).fetchall()
        finally:
            conn.close()

        for row in rows:
            if exclude_section_id and row["sectionId"] == exclude_section_id:
                continue

            existing_days = cls._parse_days(row["days"])
            if not (new_days & existing_days):
                continue

            if not cls._times_overlap(time_slot, row["timeSlot"]):
                continue

            if row["instructor"].strip().lower() == (instructor or "").strip().lower():
                return (
                    f"Instructor Conflict: {instructor} is already teaching "
                    f"{row['sectionId']} ({row['courseCode']}) on {row['days']} at {row['timeSlot']}."
                )

            if row["room"].strip().lower() == (room or "").strip().lower():
                return (
                    f"Room Conflict: Room {room} is already booked for "
                    f"{row['sectionId']} ({row['courseCode']}) on {row['days']} at {row['timeSlot']}."
                )

        return None

    @staticmethod
    def get_catalog_overview():
        """Fetch all courses and sections for the admin dashboard."""
        conn = get_db_connection()
        try:
            courses = conn.execute(
                "SELECT courseCode, courseName, credits FROM COURSES ORDER BY courseCode"
            ).fetchall()
            sections = conn.execute(
                """
                SELECT sectionId, courseCode, days, timeSlot, room, instructor, capacity, enrolledCount
                FROM COURSE_SECTIONS
                ORDER BY courseCode, sectionId
                """
            ).fetchall()
            return courses, sections
        finally:
            conn.close()

    @staticmethod
    def add_course(course_code, course_name, credits):
        code = (course_code or "").strip().upper()
        name = (course_name or "").strip()
        try:
            credits_val = int(credits)
        except (TypeError, ValueError):
            return False, "Credits must be a valid integer between 1 and 6."

        if not code or not name:
            return False, "Course code and course name are required."
        if credits_val < 1 or credits_val > 6:
            return False, "Credits must be between 1 and 6."

        conn = get_db_connection()
        try:
            existing = conn.execute(
                "SELECT 1 FROM COURSES WHERE courseCode = ?", (code,)
            ).fetchone()
            if existing:
                return False, f"Course {code} already exists."

            conn.execute(
                "INSERT INTO COURSES (courseCode, courseName, credits) VALUES (?, ?, ?)",
                (code, name, credits_val),
            )
            conn.commit()
            return True, f"Course {code} ({name}) added successfully."
        finally:
            conn.close()

    @staticmethod
    def delete_course(course_code):
        code = (course_code or "").strip().upper()
        conn = get_db_connection()
        try:
            in_records = conn.execute(
                "SELECT 1 FROM ACADEMIC_RECORDS WHERE courseCode = ? LIMIT 1", (code,)
            ).fetchone()
            if in_records:
                return False, f"Cannot delete {code}: it is referenced in student academic records."

            cur = conn.execute("DELETE FROM COURSES WHERE courseCode = ?", (code,))
            conn.commit()
            if cur.rowcount == 0:
                return False, f"Course {code} not found."
            return True, f"Course {code} deleted successfully."
        finally:
            conn.close()

    @classmethod
    def add_section(cls, section_id, course_code, days, time_slot, room, instructor, capacity):
        sec_id = (section_id or "").strip().upper()
        code = (course_code or "").strip().upper()
        days_val = (days or "").strip()
        slot_val = (time_slot or "").strip()
        room_val = (room or "").strip()
        inst_val = (instructor or "").strip()

        try:
            cap_val = int(capacity)
        except (TypeError, ValueError):
            return False, "Capacity must be a positive integer."

        if not all([sec_id, code, days_val, slot_val, room_val, inst_val]):
            return False, "All section fields are required."
        if cap_val <= 0:
            return False, "Capacity must be greater than 0."

        conflict = cls.check_section_conflicts(days_val, slot_val, room_val, inst_val)
        if conflict:
            return False, conflict

        conn = get_db_connection()
        try:
            course_exists = conn.execute(
                "SELECT 1 FROM COURSES WHERE courseCode = ?", (code,)
            ).fetchone()
            if not course_exists:
                return False, f"Course {code} does not exist. Add the course first."

            sec_exists = conn.execute(
                "SELECT 1 FROM COURSE_SECTIONS WHERE sectionId = ?", (sec_id,)
            ).fetchone()
            if sec_exists:
                return False, f"Section {sec_id} already exists."

            conn.execute(
                """
                INSERT INTO COURSE_SECTIONS
                    (sectionId, courseCode, days, timeSlot, room, instructor, capacity, enrolledCount)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (sec_id, code, days_val, slot_val, room_val, inst_val, cap_val),
            )
            conn.commit()
            return True, f"Section {sec_id} added successfully."
        finally:
            conn.close()

    @staticmethod
    def delete_section(section_id):
        sec_id = (section_id or "").strip().upper()
        conn = get_db_connection()
        try:
            cur = conn.execute("DELETE FROM COURSE_SECTIONS WHERE sectionId = ?", (sec_id,))
            conn.commit()
            if cur.rowcount == 0:
                return False, f"Section {sec_id} not found."
            return True, f"Section {sec_id} deleted successfully."
        finally:
            conn.close()


from flask import Blueprint

admin_bp = Blueprint("admin", __name__)


def _require_admin():
    """Enforce authentication and SystemAdmin role."""
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    if session.get("role") != "SystemAdmin":
        abort(403)
    return None


@admin_bp.route("/admin", methods=["GET"])
def admin_home():
    guard = _require_admin()
    if guard is not None:
        return guard
    courses, sections = AdminController.get_catalog_overview()
    return render_template("admin.html", courses=courses, sections=sections)


@admin_bp.route("/admin/courses/add", methods=["POST"])
def admin_add_course():
    guard = _require_admin()
    if guard is not None:
        return guard
    ok, msg = AdminController.add_course(
        request.form.get("courseCode"),
        request.form.get("courseName"),
        request.form.get("credits"),
    )
    flash(msg, "success" if ok else "error")
    return redirect(url_for("admin.admin_home"))


@admin_bp.route("/admin/courses/delete", methods=["POST"])
def admin_delete_course():
    guard = _require_admin()
    if guard is not None:
        return guard
    ok, msg = AdminController.delete_course(request.form.get("courseCode"))
    flash(msg, "success" if ok else "error")
    return redirect(url_for("admin.admin_home"))


@admin_bp.route("/admin/sections/add", methods=["POST"])
def admin_add_section():
    guard = _require_admin()
    if guard is not None:
        return guard
    ok, msg = AdminController.add_section(
        request.form.get("sectionId"),
        request.form.get("courseCode"),
        request.form.get("days"),
        request.form.get("timeSlot"),
        request.form.get("room"),
        request.form.get("instructor"),
        request.form.get("capacity"),
    )
    flash(msg, "success" if ok else "error")
    return redirect(url_for("admin.admin_home"))


@admin_bp.route("/admin/sections/delete", methods=["POST"])
def admin_delete_section():
    guard = _require_admin()
    if guard is not None:
        return guard
    ok, msg = AdminController.delete_section(request.form.get("sectionId"))
    flash(msg, "success" if ok else "error")
    return redirect(url_for("admin.admin_home"))


def register_admin_routes(app):
    """Backwards-compatible helper that registers the admin Blueprint."""
    if "admin" not in app.blueprints:
        app.register_blueprint(admin_bp)