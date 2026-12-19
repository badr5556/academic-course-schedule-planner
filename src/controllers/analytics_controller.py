from flask import Blueprint, render_template, jsonify, session, redirect, url_for, abort, request
from src.database.db import get_db_connection

analytics_bp = Blueprint("analytics", __name__)


class AnalyticsController:
    @staticmethod
    def get_summary():
        """Compute catalog, enrollment, schedule, waitlist, and student analytics."""
        conn = get_db_connection()
        try:
            courses_count = conn.execute(
                "SELECT COUNT(*) AS cnt FROM COURSES"
            ).fetchone()["cnt"]

            sec_row = conn.execute(
                """
                SELECT COUNT(*) AS cnt,
                       COALESCE(SUM(capacity), 0) AS total_cap,
                       COALESCE(SUM(enrolledCount), 0) AS total_enrolled
                FROM COURSE_SECTIONS
                """
            ).fetchone()
            sections_count = sec_row["cnt"]
            total_capacity = sec_row["total_cap"] or 0
            total_enrolled = sec_row["total_enrolled"] or 0
            occupancy_rate = (
                round((total_enrolled / total_capacity) * 100, 1)
                if total_capacity > 0
                else 0.0
            )

            stu_row = conn.execute(
                """
                SELECT COUNT(*) AS cnt,
                       AVG(cgpa) AS avg_cgpa
                FROM STUDENTS
                """
            ).fetchone()
            students_count = stu_row["cnt"]
            avg_cgpa = round(float(stu_row["avg_cgpa"]), 2) if stu_row["avg_cgpa"] is not None else 0.0

            active_waitlist = conn.execute(
                "SELECT COUNT(*) AS cnt FROM WAITLIST_ENTRIES WHERE status = 'Waiting'"
            ).fetchone()["cnt"]

            schedule_rows = conn.execute(
                """
                SELECT status, COUNT(*) AS count
                FROM SCHEDULES
                GROUP BY status
                ORDER BY count DESC, status ASC
                """
            ).fetchall()
            schedule_statuses = [dict(r) for r in schedule_rows]

            top_course_rows = conn.execute(
                """
                SELECT c.courseCode,
                       c.courseName,
                       COUNT(s.sectionId) AS sections_count,
                       COALESCE(SUM(s.enrolledCount), 0) AS total_enrolled,
                       COALESCE(SUM(s.capacity), 0) AS total_capacity
                FROM COURSES c
                LEFT JOIN COURSE_SECTIONS s ON s.courseCode = c.courseCode
                GROUP BY c.courseCode, c.courseName
                ORDER BY total_enrolled DESC, c.courseCode ASC
                LIMIT 10
                """
            ).fetchall()
            top_courses = []
            for r in top_course_rows:
                item = dict(r)
                cap = item["total_capacity"] or 0
                item["fill_rate"] = round((item["total_enrolled"] / cap) * 100, 1) if cap > 0 else 0.0
                top_courses.append(item)

            waitlist_rows = conn.execute(
                """
                SELECT w.sectionId,
                       s.courseCode,
                       s.instructor,
                       s.enrolledCount,
                       s.capacity,
                       COUNT(w.entryId) AS waiting_count
                FROM WAITLIST_ENTRIES w
                JOIN COURSE_SECTIONS s ON s.sectionId = w.sectionId
                WHERE w.status = 'Waiting'
                GROUP BY w.sectionId, s.courseCode, s.instructor, s.enrolledCount, s.capacity
                ORDER BY waiting_count DESC, w.sectionId ASC
                LIMIT 10
                """
            ).fetchall()
            waitlist_hotspots = [dict(r) for r in waitlist_rows]

            major_rows = conn.execute(
                """
                SELECT major,
                       COUNT(*) AS students_count,
                       ROUND(AVG(cgpa), 2) AS avg_cgpa
                FROM STUDENTS
                GROUP BY major
                ORDER BY students_count DESC, major ASC
                """
            ).fetchall()
            students_by_major = [dict(r) for r in major_rows]

            near_full_rows = conn.execute(
                """
                SELECT sectionId, courseCode, instructor, room, days, timeSlot, enrolledCount, capacity
                FROM COURSE_SECTIONS
                WHERE capacity > 0 AND (CAST(enrolledCount AS FLOAT) / capacity) >= 0.8
                ORDER BY (CAST(enrolledCount AS FLOAT) / capacity) DESC, sectionId ASC
                """
            ).fetchall()
            near_full_sections = []
            for r in near_full_rows:
                item = dict(r)
                item["fill_rate"] = round((item["enrolledCount"] / item["capacity"]) * 100, 1)
                near_full_sections.append(item)

            return {
                "overview": {
                    "courses_count": courses_count,
                    "sections_count": sections_count,
                    "students_count": students_count,
                    "avg_cgpa": avg_cgpa,
                    "total_enrolled": total_enrolled,
                    "total_capacity": total_capacity,
                    "occupancy_rate": occupancy_rate,
                    "active_waitlist": active_waitlist,
                },
                "schedule_statuses": schedule_statuses,
                "top_courses": top_courses,
                "waitlist_hotspots": waitlist_hotspots,
                "students_by_major": students_by_major,
                "near_full_sections": near_full_sections,
            }
        finally:
            conn.close()


def _require_admin():
    """Enforce authentication and SystemAdmin role (consistent with src/app.py)."""
    if not session.get("user_id"):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Authentication required"}), 401
        return redirect(url_for("login"))
    if session.get("role") != "SystemAdmin":
        if request.path.startswith("/api/"):
            return jsonify({"error": "Forbidden"}), 403
        abort(403)
    return None


@analytics_bp.route("/admin/analytics", methods=["GET"])
def analytics_page():
    guard = _require_admin()
    if guard is not None:
        return guard
    data = AnalyticsController.get_summary()
    return render_template("analytics.html", analytics=data)


@analytics_bp.route("/api/admin/analytics", methods=["GET"])
def analytics_api():
    guard = _require_admin()
    if guard is not None:
        return guard
    return jsonify(AnalyticsController.get_summary())