import uuid
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, abort

try:
    from database.db import get_db_connection
except ImportError:
    from src.database.db import get_db_connection

schedule_bp = Blueprint("schedule", __name__)

DAYS = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu"]
TIME_SLOTS = [
    "08:00 AM - 10:00 AM",
    "10:00 AM - 12:00 PM",
    "12:00 PM - 02:00 PM",
    "02:00 PM - 04:00 PM",
    "04:00 PM - 06:00 PM",
]


def _require_student_id():
    if not session.get("user_id"):
        return None, redirect(url_for("login"))
    if session.get("role") != "Student":
        abort(403)
    student_id = session.get("studentId")
    if not student_id:
        abort(403)
    return student_id, None


def parse_minutes(time_str):
    t = datetime.strptime(time_str.strip(), "%I:%M %p")
    return t.hour * 60 + t.minute


def parse_time_range(time_slot):
    parts = time_slot.split("-")
    if len(parts) != 2:
        return None, None
    return parse_minutes(parts[0]), parse_minutes(parts[1])


def times_overlap(slot_a, slot_b):
    s1, e1 = parse_time_range(slot_a)
    s2, e2 = parse_time_range(slot_b)
    if s1 is None or s2 is None:
        return slot_a.strip() == slot_b.strip()
    return s1 < e2 and s2 < e1


def days_overlap(days_a, days_b):
    set_a = {d.strip() for d in days_a.replace("/", ",").split(",") if d.strip()}
    set_b = {d.strip() for d in days_b.replace("/", ",").split(",") if d.strip()}
    return bool(set_a & set_b)


def map_to_grid_slot(time_slot):
    if time_slot in TIME_SLOTS:
        return time_slot
    start_min, _ = parse_time_range(time_slot)
    if start_min is None:
        return TIME_SLOTS[0]
    if start_min < 600:
        return "08:00 AM - 10:00 AM"
    if start_min < 720:
        return "10:00 AM - 12:00 PM"
    if start_min < 840:
        return "12:00 PM - 02:00 PM"
    if start_min < 960:
        return "02:00 PM - 04:00 PM"
    return "04:00 PM - 06:00 PM"


def get_section_type(section_id):
    upper_id = section_id.upper()
    if "-LEC-" in upper_id:
        return "LEC"
    if "-LAB-" in upper_id:
        return "LAB"
    if "-TUT-" in upper_id:
        return "TUT"
    return "OTHER"


def get_or_create_schedule(conn, student_id, semester="Fall 2026"):
    schedule = conn.execute(
        """
        SELECT * FROM SCHEDULES
        WHERE studentId = ? AND semester = ? AND status != 'Completed'
        """,
        (student_id, semester),
    ).fetchone()

    if not schedule:
        new_id = f"SCH-{uuid.uuid4().hex[:8].upper()}"
        conn.execute(
            """
            INSERT INTO SCHEDULES (scheduleId, studentId, semester, status, advisorComment)
            VALUES (?, ?, ?, 'Draft', NULL)
            """,
            (new_id, student_id, semester),
        )
        conn.commit()
        schedule = conn.execute(
            "SELECT * FROM SCHEDULES WHERE scheduleId = ?", (new_id,)
        ).fetchone()

    return schedule


def compute_schedule_credits(sections):
    seen_courses = {}
    for sec in sections:
        code = sec["courseCode"]
        if code not in seen_courses:
            seen_courses[code] = sec["credits"]
    return sum(seen_courses.values())


def validate_add_section(conn, student, current_sections, target_section):
    for sec in current_sections:
        if sec["sectionId"] == target_section["sectionId"]:
            return False, f"Section {target_section['sectionId']} is already in your schedule."

    if target_section["enrolledCount"] >= target_section["capacity"]:
        return (
            False,
            f"Section {target_section['sectionId']} is full ({target_section['enrolledCount']}/{target_section['capacity']}). Click 'Join Waitlist' instead.",
        )

    target_type = get_section_type(target_section["sectionId"])
    for sec in current_sections:
        if (
            sec["courseCode"] == target_section["courseCode"]
            and get_section_type(sec["sectionId"]) == target_type
        ):
            return (
                False,
                f"You already registered a {target_type} section ({sec['sectionId']}) for {target_section['courseCode']}.",
            )

    existing_codes = {sec["courseCode"] for sec in current_sections}
    current_credits = compute_schedule_credits(current_sections)
    added_credits = 0 if target_section["courseCode"] in existing_codes else target_section["credits"]
    if current_credits + added_credits > 18:
        return (
            False,
            f"Credit Limit Exceeded: Adding {target_section['courseCode']} brings total credits to {current_credits + added_credits} (Maximum allowed is 18).",
        )

    for sec in current_sections:
        if days_overlap(sec["days"], target_section["days"]) and times_overlap(
            sec["timeSlot"], target_section["timeSlot"]
        ):
            return (
                False,
                f"Time Clash Detected: {target_section['sectionId']} ({target_section['days']} {target_section['timeSlot']}) clashes with {sec['sectionId']} ({sec['days']} {sec['timeSlot']}).",
            )

    if target_type in ("LAB", "TUT"):
        has_lec = any(
            sec["courseCode"] == target_section["courseCode"]
            and get_section_type(sec["sectionId"]) == "LEC"
            for sec in current_sections
        )
        lec_exists = conn.execute(
            "SELECT 1 FROM COURSE_SECTIONS WHERE courseCode = ? AND sectionId LIKE '%-LEC-%'",
            (target_section["courseCode"],),
        ).fetchone()
        if lec_exists and not has_lec:
            return (
                False,
                f"Corequisite Rule: You must add a Lecture (LEC) section for {target_section['courseCode']} before adding {target_section['sectionId']}.",
            )

    prereqs = conn.execute(
        "SELECT requiredCourseCode, relationType FROM COURSE_PREREQUISITES WHERE courseCode = ?",
        (target_section["courseCode"],),
    ).fetchall()

    passed_rows = conn.execute(
        "SELECT DISTINCT courseCode FROM ACADEMIC_RECORDS WHERE studentId = ? AND UPPER(grade) NOT IN ('F', 'W', 'I')",
        (student["studentId"],),
    ).fetchall()
    passed_codes = {row["courseCode"] for row in passed_rows}

    for pr in prereqs:
        req_code = pr["requiredCourseCode"]
        rel_type = pr["relationType"]
        if rel_type == "Prerequisite" and req_code not in passed_codes:
            return (
                False,
                f"Prerequisite Not Met: {target_section['courseCode']} requires passing {req_code} first.",
            )
        if (
            rel_type == "Corequisite"
            and req_code not in passed_codes
            and req_code not in existing_codes
        ):
            return (
                False,
                f"Corequisite Not Met: {target_section['courseCode']} requires {req_code} to be taken concurrently or passed.",
            )

    return True, ""


@schedule_bp.route("/timetable", methods=["GET"])
def timetable_builder():
    student_id, err = _require_student_id()
    if err:
        return err

    search_query = request.args.get("q", "").strip()
    no_thursday = request.args.get("no_thursday", "") == "1"

    conn = get_db_connection()

    student = conn.execute(
        """
        SELECT s.*, u.name
        FROM STUDENTS s
        JOIN USERS u ON s.userId = u.userId
        WHERE s.studentId = ?
        """,
        (student_id,),
    ).fetchone()

    if not student:
        conn.close()
        return f"Student {student_id} not found.", 404

    schedule = get_or_create_schedule(conn, student_id)

    current_sections = conn.execute(
        """
        SELECT cs.*, c.courseName, c.credits
        FROM SCHEDULE_SECTIONS ss
        JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId
        JOIN COURSES c ON cs.courseCode = c.courseCode
        WHERE ss.scheduleId = ?
        ORDER BY cs.courseCode, cs.sectionId
        """,
        (schedule["scheduleId"],),
    ).fetchall()

    total_credits = compute_schedule_credits(current_sections)
    registered_section_ids = {sec["sectionId"] for sec in current_sections}

    grid = {slot: {day: [] for day in DAYS} for slot in TIME_SLOTS}
    for sec in current_sections:
        slot_key = map_to_grid_slot(sec["timeSlot"])
        sec_days = [d.strip() for d in sec["days"].replace("/", ",").split(",") if d.strip()]
        for d in sec_days:
            if d in grid[slot_key]:
                grid[slot_key][d].append(sec)

    sql = """
        SELECT cs.*, c.courseName, c.credits
        FROM COURSE_SECTIONS cs
        JOIN COURSES c ON cs.courseCode = c.courseCode
        WHERE 1=1
    """
    params = []

    if search_query:
        sql += " AND (cs.courseCode LIKE ? OR c.courseName LIKE ? OR cs.instructor LIKE ? OR cs.sectionId LIKE ?)"
        like_val = f"%{search_query}%"
        params.extend([like_val, like_val, like_val, like_val])

    if no_thursday:
        sql += " AND cs.days NOT LIKE '%Thu%'"

    sql += " ORDER BY cs.courseCode, cs.sectionId"
    available_sections = conn.execute(sql, params).fetchall()

    waitlist_entries = conn.execute(
        """
        SELECT w.*, cs.courseCode, cs.days, cs.timeSlot, c.courseName
        FROM WAITLIST_ENTRIES w
        JOIN COURSE_SECTIONS cs ON w.sectionId = cs.sectionId
        JOIN COURSES c ON cs.courseCode = c.courseCode
        WHERE w.studentId = ? AND w.status IN ('Waiting', 'Offered')
        ORDER BY w.timestamp DESC
        """,
        (student_id,),
    ).fetchall()

    waitlisted_section_ids = {w["sectionId"] for w in waitlist_entries}

    conn.close()

    return render_template(
        "timetable.html",
        student=student,
        schedule=schedule,
        current_sections=current_sections,
        total_credits=total_credits,
        registered_section_ids=registered_section_ids,
        waitlisted_section_ids=waitlisted_section_ids,
        waitlist_entries=waitlist_entries,
        available_sections=available_sections,
        grid=grid,
        days=DAYS,
        time_slots=TIME_SLOTS,
        search_query=search_query,
        no_thursday=no_thursday,
    )


@schedule_bp.route("/schedule/add", methods=["POST"])
def add_section():
    student_id, err = _require_student_id()
    if err:
        return err

    section_id = request.form.get("section_id", "")

    conn = get_db_connection()

    student = conn.execute("SELECT * FROM STUDENTS WHERE studentId = ?", (student_id,)).fetchone()
    target_section = conn.execute(
        """
        SELECT cs.*, c.courseName, c.credits
        FROM COURSE_SECTIONS cs
        JOIN COURSES c ON cs.courseCode = c.courseCode
        WHERE cs.sectionId = ?
        """,
        (section_id,),
    ).fetchone()

    if not student or not target_section:
        conn.close()
        flash("Invalid student or section selected.", "error")
        return redirect(url_for("schedule.timetable_builder"))

    schedule = get_or_create_schedule(conn, student_id)

    current_sections = conn.execute(
        """
        SELECT cs.*, c.courseName, c.credits
        FROM SCHEDULE_SECTIONS ss
        JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId
        JOIN COURSES c ON cs.courseCode = c.courseCode
        WHERE ss.scheduleId = ?
        """,
        (schedule["scheduleId"],),
    ).fetchall()

    is_valid, error_msg = validate_add_section(conn, student, current_sections, target_section)
    if not is_valid:
        conn.close()
        flash(error_msg, "error")
        return redirect(url_for("schedule.timetable_builder"))

    conn.execute(
        "INSERT INTO SCHEDULE_SECTIONS (scheduleId, sectionId) VALUES (?, ?)",
        (schedule["scheduleId"], section_id),
    )
    conn.execute(
        "UPDATE COURSE_SECTIONS SET enrolledCount = enrolledCount + 1 WHERE sectionId = ?",
        (section_id,),
    )
    if schedule["status"] in ("Approved", "Rejected"):
        conn.execute(
            "UPDATE SCHEDULES SET status = 'Draft' WHERE scheduleId = ?",
            (schedule["scheduleId"],),
        )

    conn.commit()
    conn.close()

    flash(f"Added {section_id} ({target_section['courseName']}) to your schedule.", "success")
    return redirect(url_for("schedule.timetable_builder"))


@schedule_bp.route("/schedule/remove", methods=["POST"])
def remove_section():
    student_id, err = _require_student_id()
    if err:
        return err

    section_id = request.form.get("section_id", "")

    conn = get_db_connection()
    schedule = get_or_create_schedule(conn, student_id)

    target = conn.execute(
        "SELECT * FROM COURSE_SECTIONS WHERE sectionId = ?", (section_id,)
    ).fetchone()

    if target:
        conn.execute(
            "DELETE FROM SCHEDULE_SECTIONS WHERE scheduleId = ? AND sectionId = ?",
            (schedule["scheduleId"], section_id),
        )
        conn.execute(
            "UPDATE COURSE_SECTIONS SET enrolledCount = MAX(0, enrolledCount - 1) WHERE sectionId = ?",
            (section_id,),
        )

        if get_section_type(section_id) == "LEC":
            dependent_sections = conn.execute(
                """
                SELECT cs.sectionId
                FROM SCHEDULE_SECTIONS ss
                JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId
                WHERE ss.scheduleId = ? AND cs.courseCode = ?
                """,
                (schedule["scheduleId"], target["courseCode"]),
            ).fetchall()

            for dep in dependent_sections:
                conn.execute(
                    "DELETE FROM SCHEDULE_SECTIONS WHERE scheduleId = ? AND sectionId = ?",
                    (schedule["scheduleId"], dep["sectionId"]),
                )
                conn.execute(
                    "UPDATE COURSE_SECTIONS SET enrolledCount = MAX(0, enrolledCount - 1) WHERE sectionId = ?",
                    (dep["sectionId"],),
                )

        if schedule["status"] in ("Approved", "Rejected"):
            conn.execute(
                "UPDATE SCHEDULES SET status = 'Draft' WHERE scheduleId = ?",
                (schedule["scheduleId"],),
            )

        conn.commit()
        flash(f"Removed {section_id} from your schedule.", "success")

    conn.close()
    return redirect(url_for("schedule.timetable_builder"))


@schedule_bp.route("/schedule/waitlist", methods=["POST"])
def join_waitlist():
    student_id, err = _require_student_id()
    if err:
        return err

    section_id = request.form.get("section_id", "")

    conn = get_db_connection()

    student = conn.execute("SELECT * FROM STUDENTS WHERE studentId = ?", (student_id,)).fetchone()
    section = conn.execute("SELECT * FROM COURSE_SECTIONS WHERE sectionId = ?", (section_id,)).fetchone()

    if not student or not section:
        conn.close()
        flash("Invalid student or section.", "error")
        return redirect(url_for("schedule.timetable_builder"))

    existing = conn.execute(
        """
        SELECT 1 FROM WAITLIST_ENTRIES
        WHERE studentId = ? AND sectionId = ? AND status IN ('Waiting', 'Offered')
        """,
        (student_id, section_id),
    ).fetchone()

    if existing:
        conn.close()
        flash(f"You are already on the waitlist for {section_id}.", "error")
        return redirect(url_for("schedule.timetable_builder"))

    priority_score = round((float(student["gpa"]) * 20.0) + (int(student["semester"]) * 2.5), 2)
    entry_id = f"WL-{uuid.uuid4().hex[:6].upper()}"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn.execute(
        """
        INSERT INTO WAITLIST_ENTRIES (entryId, studentId, sectionId, priorityScore, timestamp, status)
        VALUES (?, ?, ?, ?, ?, 'Waiting')
        """,
        (entry_id, student_id, section_id, priority_score, now_str),
    )
    conn.commit()
    conn.close()

    flash(f"Joined waitlist for {section_id} with Priority Score {priority_score}.", "success")
    return redirect(url_for("schedule.timetable_builder"))


@schedule_bp.route("/schedule/waitlist/leave", methods=["POST"])
def leave_waitlist():
    student_id, err = _require_student_id()
    if err:
        return err

    entry_id = request.form.get("entry_id", "")

    conn = get_db_connection()
    conn.execute(
        "DELETE FROM WAITLIST_ENTRIES WHERE entryId = ? AND studentId = ?",
        (entry_id, student_id),
    )
    conn.commit()
    conn.close()

    flash("Removed from waitlist.", "success")
    return redirect(url_for("schedule.timetable_builder"))


@schedule_bp.route("/schedule/submit", methods=["POST"])
def submit_schedule():
    student_id, err = _require_student_id()
    if err:
        return err

    conn = get_db_connection()
    schedule = get_or_create_schedule(conn, student_id)

    current_sections = conn.execute(
        """
        SELECT cs.*, c.courseName, c.credits
        FROM SCHEDULE_SECTIONS ss
        JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId
        JOIN COURSES c ON cs.courseCode = c.courseCode
        WHERE ss.scheduleId = ?
        """,
        (schedule["scheduleId"],),
    ).fetchall()

    total_credits = compute_schedule_credits(current_sections)
    if total_credits < 12 or total_credits > 18:
        conn.close()
        flash(
            f"Submission Blocked: Total registered credits must be between 12 and 18 (Current: {total_credits} Cr).",
            "error",
        )
        return redirect(url_for("schedule.timetable_builder"))

    conn.execute(
        "UPDATE SCHEDULES SET status = 'Pending', advisorComment = NULL WHERE scheduleId = ?",
        (schedule["scheduleId"],),
    )
    conn.commit()
    conn.close()

    flash("Schedule submitted to Academic Advisor for approval (Status: Pending).", "success")
    return redirect(url_for("schedule.timetable_builder"))