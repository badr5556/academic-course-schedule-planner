from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from src.database.db import get_db_connection

advisor_bp = Blueprint("advisor", __name__)


def _get_advisor_id() -> str:
    """Resolve active advisor ID from query params, session, or default seed account."""
    return request.args.get("advisor_id") or session.get("advisorId") or "ADV-01"


def _fetch_advisor_dashboard(advisor_id: str):
    """Fetch advisor profile, assigned student schedules, sections, and academic records."""
    conn = get_db_connection()

    advisor = conn.execute(
        """
        SELECT a.advisorId, a.department, u.name, u.email
        FROM ACADEMIC_ADVISORS a
        JOIN USERS u ON a.userId = u.userId
        WHERE a.advisorId = ?
        """,
        (advisor_id,),
    ).fetchone()

    if not advisor:
        conn.close()
        return None

    # Fetch all schedules for students assigned to this advisor (Pending first)
    schedule_rows = conn.execute(
        """
        SELECT sc.scheduleId, sc.studentId, sc.semester, sc.status, sc.advisorComment,
               u.name AS studentName, s.major, s.semester AS studentSemester,
               s.gpa, s.cgpa, s.completedCredits
        FROM SCHEDULES sc
        JOIN STUDENTS s ON sc.studentId = s.studentId
        JOIN USERS u ON s.userId = u.userId
        WHERE s.advisorId = ?
        ORDER BY CASE sc.status WHEN 'Pending' THEN 0 ELSE 1 END, sc.scheduleId
        """,
        (advisor_id,),
    ).fetchall()

    schedules = []
    for row in schedule_rows:
        item = dict(row)

        # Fetch all sections linked to this schedule
        sections = conn.execute(
            """
            SELECT cs.sectionId, cs.courseCode, c.courseName, c.credits,
                   cs.days, cs.timeSlot, cs.room, cs.instructor
            FROM SCHEDULE_SECTIONS ss
            JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId
            JOIN COURSES c ON cs.courseCode = c.courseCode
            WHERE ss.scheduleId = ?
            ORDER BY cs.courseCode, cs.sectionId
            """,
            (item["scheduleId"],),
        ).fetchall()
        item["sections"] = [dict(sec) for sec in sections]

        # Sum unique course credits (avoid double-counting Lecture + Lab of the same course)
        unique_courses = {sec["courseCode"]: sec["credits"] for sec in item["sections"]}
        item["totalCredits"] = sum(unique_courses.values())

        # Fetch student's historical academic records for advisor review
        records = conn.execute(
            """
            SELECT ar.courseCode, c.courseName, c.credits, ar.grade, ar.semester
            FROM ACADEMIC_RECORDS ar
            JOIN COURSES c ON ar.courseCode = c.courseCode
            WHERE ar.studentId = ?
            ORDER BY ar.semester, ar.courseCode
            """,
            (item["studentId"],),
        ).fetchall()
        item["academicRecords"] = [dict(rec) for rec in records]

        schedules.append(item)

    conn.close()
    return {"advisor": dict(advisor), "schedules": schedules}


@advisor_bp.route("/advisor", methods=["GET"])
def advisor_view():
    advisor_id = _get_advisor_id()
    data = _fetch_advisor_dashboard(advisor_id)
    if not data:
        return "Advisor not found", 404
    return render_template("advisor_review.html", data=data)


@advisor_bp.route("/api/advisor/review", methods=["POST"])
def review_schedule():
    """
    Approve or reject a submitted student schedule and save advisor feedback (FR-11).
    Supports both JSON API requests and standard HTML form submissions.
    """
    payload = request.get_json(silent=True) or {} if request.is_json else request.form

    schedule_id = payload.get("scheduleId")
    action = str(payload.get("action", "")).strip().capitalize()
    comment = str(payload.get("advisorComment", "")).strip()

    if action == "Approve":
        action = "Approved"
    elif action == "Reject":
        action = "Rejected"

    if not schedule_id or action not in ("Approved", "Rejected"):
        return jsonify({"error": "Invalid scheduleId or action (must be Approved or Rejected)."}), 400

    if action == "Rejected" and not comment:
        return jsonify({"error": "A feedback comment is required when rejecting a schedule."}), 400

    conn = get_db_connection()
    existing = conn.execute(
        "SELECT scheduleId FROM SCHEDULES WHERE scheduleId = ?", (schedule_id,)
    ).fetchone()

    if not existing:
        conn.close()
        return jsonify({"error": "Schedule not found."}), 404

    final_comment = comment if comment else "Approved by academic advisor."
    conn.execute(
        "UPDATE SCHEDULES SET status = ?, advisorComment = ? WHERE scheduleId = ?",
        (action, final_comment, schedule_id),
    )
    conn.commit()
    conn.close()

    if request.is_json:
        return jsonify({
            "message": f"Schedule {schedule_id} marked as {action}.",
            "scheduleId": schedule_id,
            "status": action,
            "advisorComment": final_comment,
        }), 200

    return redirect(url_for("advisor.advisor_view"))