from flask import Blueprint, render_template, jsonify, session, redirect, url_for, abort, request
from src.repositories.analytics_repository import AnalyticsRepository

analytics_bp = Blueprint("analytics", __name__)
analytics_repo = AnalyticsRepository()


class AnalyticsController:
    @staticmethod
    def get_summary():
        """Compute catalog, enrollment, schedule, waitlist, and student analytics."""
        # Fetch overview counters from AnalyticsRepository
        courses_count = analytics_repo.get_courses_count()

        sec_row = analytics_repo.get_sections_stats()
        sections_count = sec_row["cnt"]
        total_capacity = sec_row["total_cap"] or 0
        total_enrolled = sec_row["total_enrolled"] or 0
        occupancy_rate = (
            round((total_enrolled / total_capacity) * 100, 1)
            if total_capacity > 0
            else 0.0
        )

        stu_row = analytics_repo.get_students_stats()
        students_count = stu_row["cnt"]
        avg_cgpa = round(float(stu_row["avg_cgpa"]), 2) if stu_row["avg_cgpa"] is not None else 0.0

        active_waitlist = analytics_repo.get_active_waitlist_count()
        schedule_statuses = [dict(r) for r in analytics_repo.get_schedule_status_counts()]

        # Compute fill rates for top enrolled courses
        top_courses = []
        for r in analytics_repo.get_top_courses(limit=10):
            item = dict(r)
            cap = item["total_capacity"] or 0
            item["fill_rate"] = round((item["total_enrolled"] / cap) * 100, 1) if cap > 0 else 0.0
            top_courses.append(item)

        waitlist_hotspots = [dict(r) for r in analytics_repo.get_waitlist_hotspots(limit=10)]
        students_by_major = [dict(r) for r in analytics_repo.get_students_by_major()]

        # Compute fill rates for sections at or above 80% capacity
        near_full_sections = []
        for r in analytics_repo.get_near_full_sections(threshold=0.8):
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