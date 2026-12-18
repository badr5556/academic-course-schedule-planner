from flask import Blueprint, render_template, session, redirect, url_for, abort
from src.database.db import get_db_connection
from src.models.user import Student

gpa_bp = Blueprint("gpa", __name__)

CURRICULUM_TRACKS = {
    "Software Development": [
        "CSAI 100", "CSAI 101", "CSAI 102", "CSAI 252", "CSAI 151",
        "MATH 103", "MATH 104", "SW 151", "PHYS 103",
        "CSAI 201", "CSAI 202", "CSAI 203", "PHYS 104", "MATH 105",
        "CSAI 301", "SW 301", "SW 252", "SW 302", "SWAPD 301", "SWGCG 301", "SWHCI 301",
        "SW 401", "SWAPD 401", "SWAPD 402", "SW 402", "SWGCG 401", "SWGCG 402",
        "SWHCI 401", "SWHCI 402", "CSAI 498",
    ],
    "Data Science & AI": [
        "CSAI 100", "CSAI 101", "CSAI 102", "CSAI 252", "CSAI 151",
        "MATH 103", "MATH 104", "DSAI 104", "DSAI 103",
        "CSAI 201", "CSAI 202", "MATH 105", "CSAI 205", "DSAI 203",
        "CSAI 203", "CSAI 301", "DSAI 307", "DSAI 308", "MATH 303",
        "DSAI 403", "CSAI 302", "DSAI 402", "DSAI 456", "CSAI 498",
    ],
    "Information Technology": [
        "CSAI 100", "CSAI 101", "CSAI 102", "CSAI 252", "CSAI 151",
        "MATH 103", "MATH 104", "IT 101", "IT 102", "IT 103",
        "CSAI 201", "CSAI 202", "MATH 105", "CSAI 205", "IT 205",
        "CSAI 203", "CSAI 301", "IT 308", "ITNS 301", "MATH 205",
        "ITNS 403", "ITNS 404", "ITNS 406", "IT 402", "IT 411", "CSAI 498",
    ],
}

GRADE_POINTS = Student.GRADE_POINTS


def _get_student_id():
    if not session.get("user_id"):
        return None
    if session.get("role") != "Student":
        abort(403)
    return session.get("studentId")


def _compute_gpa_and_audit(student_id: str):
    conn = get_db_connection()
    student_row = conn.execute(
        """
        SELECT s.*, u.name, u.email
        FROM STUDENTS s
        JOIN USERS u ON s.userId = u.userId
        WHERE s.studentId = ?
        """,
        (student_id,),
    ).fetchone()

    if not student_row:
        conn.close()
        return None

    records = conn.execute(
        """
        SELECT ar.recordId, ar.courseCode, c.courseName, c.credits, ar.grade, ar.semester
        FROM ACADEMIC_RECORDS ar
        JOIN COURSES c ON ar.courseCode = c.courseCode
        WHERE ar.studentId = ?
        ORDER BY ar.semester, ar.courseCode
        """,
        (student_id,),
    ).fetchall()

    all_courses = conn.execute(
        "SELECT courseCode, courseName, credits FROM COURSES ORDER BY courseCode"
    ).fetchall()
    course_map = {row["courseCode"]: dict(row) for row in all_courses}
    conn.close()

    records_list = [dict(r) for r in records]

    total_points = 0.0
    total_credits = 0
    passed_codes = set()
    for rec in records_list:
        grade = str(rec["grade"]).strip().upper()
        pts = GRADE_POINTS.get(grade)
        if pts is not None:
            cr = int(rec["credits"])
            total_points += pts * cr
            total_credits += cr
            if pts > 0.0:
                passed_codes.add(rec["courseCode"])

    calculated_cgpa = (
        round(total_points / total_credits, 2)
        if total_credits > 0
        else float(student_row["cgpa"])
    )
    completed_credits = (
        total_credits if total_credits > 0 else int(student_row["completedCredits"])
    )

    major = student_row["major"]
    track_codes = CURRICULUM_TRACKS.get(major, [])
    completed_courses = []
    remaining_courses = []
    required_total_credits = 0
    completed_track_credits = 0

    for code in track_codes:
        info = course_map.get(code, {"courseCode": code, "courseName": code, "credits": 3})
        required_total_credits += int(info["credits"])
        if code in passed_codes:
            completed_courses.append(info)
            completed_track_credits += int(info["credits"])
        else:
            remaining_courses.append(info)

    progress_percent = (
        round((completed_track_credits / required_total_credits) * 100, 1)
        if required_total_credits > 0
        else 0.0
    )

    return {
        "student": dict(student_row),
        "records": records_list,
        "all_courses": list(course_map.values()),
        "current_cgpa": calculated_cgpa,
        "completed_credits": completed_credits,
        "total_quality_points": round(total_points, 2),
        "audit": {
            "major": major,
            "completed_courses": completed_courses,
            "remaining_courses": remaining_courses,
            "completed_track_credits": completed_track_credits,
            "required_total_credits": required_total_credits,
            "progress_percent": progress_percent,
        },
    }


@gpa_bp.route("/gpa", methods=["GET"])
def gpa_view():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    student_id = _get_student_id()
    if not student_id:
        abort(403)
    data = _compute_gpa_and_audit(student_id)
    if not data:
        return "Student not found", 404
    return render_template(
        "gpa_calculator.html",
        data=data,
        grade_options=list(GRADE_POINTS.keys()),
    )