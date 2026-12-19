import re, uuid
from datetime import datetime
from flask import Blueprint, Response, abort, flash, redirect, render_template, request, session, url_for
from fpdf import FPDF

try:
    from src.database.db import get_db_connection
except ImportError:
    from database.db import get_db_connection

schedule_bp = Blueprint("schedule", __name__)
DAYS = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu"]
TIME_SLOTS = [
    "08:00 AM - 10:00 AM", "10:00 AM - 12:00 PM", "12:00 PM - 02:00 PM",
    "02:00 PM - 04:00 PM", "04:00 PM - 06:00 PM", "06:00 PM - 08:00 PM", "08:00 PM - 10:00 PM",
]
PASSING_PREREQ_GRADES = {"A+", "A", "A-", "B+", "B", "B-", "C+", "C"}
_SEC_SQL = "SELECT cs.*, c.courseName, c.credits FROM COURSE_SECTIONS cs JOIN COURSES c ON cs.courseCode = c.courseCode"


# Verify active student session; redirect if logged out or return 403 for non-students.
def _require_student_id():
    if not session.get("user_id"):
        return None, redirect(url_for("login"))
    if session.get("role") != "Student" or not session.get("studentId"):
        abort(403)
    return session["studentId"], None


# Fetch the student's profile joined with their display name from USERS.
def _get_student(conn, student_id):
    return conn.execute("SELECT s.*, u.name FROM STUDENTS s JOIN USERS u ON s.userId = u.userId WHERE s.studentId = ?", (student_id,)).fetchone()


# Fetch all course sections currently registered in the given schedule.
def _get_schedule_sections(conn, schedule_id):
    return conn.execute(
        "SELECT cs.*, c.courseName, c.credits FROM SCHEDULE_SECTIONS ss "
        "JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId "
        "JOIN COURSES c ON cs.courseCode = c.courseCode WHERE ss.scheduleId = ? ORDER BY cs.courseCode, cs.sectionId",
        (schedule_id,),
    ).fetchall()


# Revert an Approved or Rejected schedule back to Draft after any modification.
def _reset_if_decided(conn, schedule):
    if schedule["status"] in ("Approved", "Rejected"):
        conn.execute("UPDATE SCHEDULES SET status = 'Draft' WHERE scheduleId = ?", (schedule["scheduleId"],))


# Sanitize text to Latin-1 so built-in FPDF Helvetica fonts do not crash.
def _pdf_safe(val):
    return str("" if val is None else val).encode("latin-1", "replace").decode("latin-1")


# Sanitize and truncate text with ellipsis to fit fixed PDF table columns.
def _clip(val, limit):
    text = _pdf_safe(val).strip()
    return text if len(text) <= limit else text[: max(0, limit - 3)] + "..."


# Extract the leading department prefix (e.g., 'CSAI') from a course code.
def extract_department(code):
    m = re.match(r"^([A-Za-z]+)", (code or "").strip())
    return m.group(1).upper() if m else ""


# Extract the course year level from the first digit in a course code.
def extract_course_year(code):
    m = re.search(r"(\d)", (code or "").strip())
    return int(m.group(1)) if m else None


# Compute the student's academic year (1-4) from semester or level.
def get_student_year(student):
    keys = student.keys() if hasattr(student, "keys") else student
    if "semester" in keys and student["semester"] is not None:
        return max(1, ((int(student["semester"]) - 1) // 2) + 1)
    return int(student["level"]) if "level" in keys and student["level"] is not None else 1


# Split a day string (comma- or slash-separated) into a clean list of days.
def split_days(days_str):
    return [d.strip() for d in (days_str or "").replace("/", ",").split(",") if d.strip()]


# Convert a 12-hour time string (e.g., '08:00 AM') into minutes since midnight.
def parse_minutes(time_str):
    t = datetime.strptime(time_str.strip(), "%I:%M %p")
    return t.hour * 60 + t.minute


# Parse a 'start - end' time slot string into a (start_min, end_min) tuple.
def parse_time_range(time_slot):
    parts = time_slot.split("-")
    if len(parts) != 2:
        return None, None
    try:
        return parse_minutes(parts[0]), parse_minutes(parts[1])
    except ValueError:
        return None, None


# Return True if two time slot ranges overlap in time.
def times_overlap(a, b):
    s1, e1 = parse_time_range(a)
    s2, e2 = parse_time_range(b)
    return a.strip() == b.strip() if s1 is None or s2 is None else (s1 < e2 and s2 < e1)


# Return True if two day strings share at least one common day.
def days_overlap(a, b):
    return bool(set(split_days(a)) & set(split_days(b)))


# Map a section's time slot to the closest 2-hour row on the timetable grid.
def map_to_grid_slot(time_slot):
    if time_slot in TIME_SLOTS:
        return time_slot
    s, _ = parse_time_range(time_slot)
    return TIME_SLOTS[0] if s is None else TIME_SLOTS[max(0, min(len(TIME_SLOTS) - 1, (s - 480) // 120))]


# Identify section type ('LEC', 'LAB', 'TUT', or 'OTHER') from its section ID.
def get_section_type(section_id):
    u = section_id.upper()
    return next((k for k in ("LEC", "LAB", "TUT") if f"-{k}-" in u), "OTHER")


# Return IDs of registered sections that conflict in day and time with the target.
def find_clashing_section_ids(current, target):
    return [s["sectionId"] for s in current if s["sectionId"] != target["sectionId"] and days_overlap(s["days"], target["days"]) and times_overlap(s["timeSlot"], target["timeSlot"])]


# Find all section IDs within a schedule that clash with each other.
def find_internal_clashes(sections):
    return {
        sid for i, a in enumerate(sections) for b in sections[i + 1:]
        if days_overlap(a["days"], b["days"]) and times_overlap(a["timeSlot"], b["timeSlot"])
        for sid in (a["sectionId"], b["sectionId"])
    }


# Detect consecutive classes in different rooms with 10 min or less between them.
def find_travel_warnings(sections, max_gap_minutes=10):
    warnings = []
    for day in DAYS:
        items = sorted(
            ((s, e, sec) for sec in sections if day in split_days(sec["days"]) for s, e in [parse_time_range(sec["timeSlot"])] if s is not None),
            key=lambda x: (x[0], x[1]),
        )
        for (_, ea, a), (sb, _, b) in zip(items, items[1:]):
            gap, ra, rb = sb - ea, str(a["room"]).strip(), str(b["room"]).strip()
            if 0 <= gap <= max_gap_minutes and ra.upper() != rb.upper():
                warnings.append(f"Short travel time on {day}: {gap} min between {a['sectionId']} ({ra}) and {b['sectionId']} ({rb}).")
    return warnings


# Retrieve the student's active schedule or create a new Draft schedule.
def get_or_create_schedule(conn, student_id, semester="Fall 2026"):
    row = conn.execute("SELECT * FROM SCHEDULES WHERE studentId = ? AND semester = ? AND status != 'Completed'", (student_id, semester)).fetchone()
    if row:
        return row
    new_id = f"SCH-{uuid.uuid4().hex[:8].upper()}"
    conn.execute("INSERT INTO SCHEDULES (scheduleId, studentId, semester, status, advisorComment) VALUES (?, ?, ?, 'Draft', NULL)", (new_id, student_id, semester))
    conn.commit()
    return conn.execute("SELECT * FROM SCHEDULES WHERE scheduleId = ?", (new_id,)).fetchone()


# Sum unique course credits in the schedule (avoids double-counting lec+lab).
def compute_schedule_credits(sections):
    return sum({s["courseCode"]: s["credits"] for s in sections}.values())


# Return course codes the student passed with grade C or higher.
def get_passed_course_codes(conn, student_id):
    return {
        r["courseCode"] for r in conn.execute("SELECT courseCode, grade FROM ACADEMIC_RECORDS WHERE studentId = ?", (student_id,))
        if (r["grade"] or "").strip().upper() in PASSING_PREREQ_GRADES
    }


# Enforce duplicate, capacity, credit limit, clash, year, lec, and prereq/coreq rules.
def validate_add_section(conn, student, current, target):
    tid, tcode = target["sectionId"], target["courseCode"]
    if any(s["sectionId"] == tid for s in current):
        return False, f"Duplicate Course: Section {tid} is already in your schedule."
    if target["enrolledCount"] >= target["capacity"]:
        return False, f"Section {tid} is full ({target['enrolledCount']}/{target['capacity']}). Click 'Join Waitlist' instead."
    t_type = get_section_type(tid)
    dup = next((s for s in current if s["courseCode"] == tcode and get_section_type(s["sectionId"]) == t_type), None)
    if dup:
        return False, f"Duplicate Course: You already registered a {t_type} section ({dup['sectionId']}) for {tcode}."
    codes = {s["courseCode"] for s in current}
    total = compute_schedule_credits(current) + (0 if tcode in codes else target["credits"])
    if total > 18:
        return False, f"Credit Limit Exceeded: Adding {tcode} brings total credits to {total} (Maximum allowed is 18)."
    clash = next((s for s in current if days_overlap(s["days"], target["days"]) and times_overlap(s["timeSlot"], target["timeSlot"])), None)
    if clash:
        return False, f"Time Clash Detected: {tid} ({target['days']} {target['timeSlot']}) clashes with {clash['sectionId']} ({clash['days']} {clash['timeSlot']})."
    cyear = extract_course_year(tcode)
    if cyear is not None and cyear >= 4 and get_student_year(student) < 4:
        return False, f"Year Restriction: {tcode} is restricted to Senior (Year 4) students."
    if t_type in ("LAB", "TUT"):
        has_lec = any(s["courseCode"] == tcode and get_section_type(s["sectionId"]) == "LEC" for s in current)
        if not has_lec and conn.execute("SELECT 1 FROM COURSE_SECTIONS WHERE courseCode = ? AND UPPER(sectionId) LIKE '%-LEC-%'", (tcode,)).fetchone():
            return False, f"Corequisite Rule: You must add a Lecture (LEC) section for {tcode} before adding {tid}."
    passed = get_passed_course_codes(conn, student["studentId"])
    for req, rel in conn.execute("SELECT requiredCourseCode, relationType FROM COURSE_PREREQUISITES WHERE courseCode = ?", (tcode,)):
        if rel == "Prerequisite" and req not in passed:
            return False, f"Prerequisite Not Met: {tcode} requires passing {req} with grade C or higher first."
        if rel == "Corequisite" and req not in passed and req not in codes:
            return False, f"Corequisite Not Met: {tcode} requires {req} to be taken concurrently or passed."
    return True, ""


# Generate a downloadable A4 PDF (Portrait/Landscape) with the weekly grid and table.
def build_schedule_pdf(student, schedule, current, total_credits, orientation="portrait"):
    land = str(orientation).lower() == "landscape"
    pdf = FPDF(orientation="L" if land else "P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    pw, lx = pdf.epw, pdf.l_margin

    # Draw a shaded header row across a PDF table.
    def draw_hdr(cols, widths, fs):
        pdf.set_fill_color(226, 232, 240); pdf.set_font("Helvetica", "B", fs)
        for (txt, align), w in zip(cols, widths):
            pdf.cell(w, 7, txt, border=1, align=align, fill=True)
        pdf.ln(7)

    pdf.set_fill_color(37, 99, 235); pdf.set_text_color(255, 255, 255); pdf.set_font("Helvetica", "B", 14 if land else 12)
    pdf.cell(pw, 10, _pdf_safe("Academic Course & Schedule Planner - Weekly Timetable"), align="C", fill=True); pdf.ln(12)
    pdf.set_text_color(30, 41, 59); pdf.set_fill_color(241, 245, 249); pdf.set_draw_color(203, 213, 225); pdf.set_font("Helvetica", "", 9 if land else 8)
    pdf.cell(pw, 6, _pdf_safe(f"Student: {student['name']} ({student['studentId']}) | Major: {student['major']} | Semester: {schedule['semester']}"), border="LTR", fill=True); pdf.ln(6)
    pdf.cell(pw, 6, _pdf_safe(f"Status: {schedule['status']} | Credits: {total_credits}/18 Cr | Layout: {'Landscape' if land else 'Portrait'} | {datetime.now().strftime('%Y-%m-%d %H:%M')}"), border="LBR", fill=True); pdf.ln(9)

    pdf.set_font("Helvetica", "B", 10); pdf.cell(pw, 6, "Weekly Grid (Sat - Thu)"); pdf.ln(7)
    grid = {slot: {d: [] for d in DAYS} for slot in TIME_SLOTS}
    for s in current:
        for d in split_days(s["days"]):
            if d in grid[map_to_grid_slot(s["timeSlot"])]:
                grid[map_to_grid_slot(s["timeSlot"])][d].append(s)

    tw = 34 if land else 28
    dw = (pw - tw) / len(DAYS)
    g_hdr, g_w, g_fs = [("Time Slot", "C")] + [(d, "C") for d in DAYS], [tw] + [dw] * len(DAYS), (8 if land else 7.5)
    pdf.set_draw_color(148, 163, 184); draw_hdr(g_hdr, g_w, g_fs)
    for slot in TIME_SLOTS:
        rh = max(12 if land else 14, max(1, *(len(grid[slot][d]) for d in DAYS)) * 10.5 + 1.5)
        if pdf.get_y() + rh > pdf.h - pdf.b_margin:
            pdf.add_page(); draw_hdr(g_hdr, g_w, g_fs)
        yt = pdf.get_y()
        pdf.set_fill_color(248, 250, 252); pdf.rect(lx, yt, tw, rh, style="DF")
        pdf.set_xy(lx + 1, yt + (rh / 2) - 3); pdf.set_font("Helvetica", "B", 7 if land else 6)
        pdf.multi_cell(tw - 2, 3.2, _pdf_safe(slot), align="C")
        for i, d in enumerate(DAYS):
            cx, items = lx + tw + i * dw, grid[slot][d]
            pdf.set_fill_color(*( (239, 246, 255) if items else (255, 255, 255) ))
            pdf.rect(cx, yt, dw, rh, style="DF" if items else "D")
            if items:
                txt = "\n---\n".join(f"{_clip(s['sectionId'], 18)}\n{_clip(s['courseCode'], 14)} | {_clip(s['room'], 10)}" for s in items)
                pdf.set_xy(cx + 1, yt + 1.5); pdf.set_font("Helvetica", "", 6.8 if land else 5.8)
                pdf.multi_cell(dw - 2, 3.3, _pdf_safe(txt))
        pdf.set_xy(lx, yt + rh)

    pdf.ln(5)
    if pdf.get_y() > pdf.h - 45:
        pdf.add_page()
    pdf.set_font("Helvetica", "B", 10); pdf.set_text_color(30, 41, 59); pdf.cell(pw, 6, "Registered Course Details"); pdf.ln(7)
    cols = [("Section ID", "L"), ("Code", "L"), ("Course Name", "L"), ("Cr", "C"), ("Days", "C"), ("Time Slot", "C"), ("Room", "C"), ("Instructor", "L")]
    cw = [pw * r for r in (0.15, 0.09, 0.23, 0.04, 0.09, 0.17, 0.08, 0.15)]
    lims = [22, 12, 34, 4, 12, 22, 12, 22] if land else [17, 10, 24, 3, 10, 19, 9, 15]
    t_fs = 7.5 if land else 6.5
    draw_hdr(cols, cw, t_fs); pdf.set_font("Helvetica", "", t_fs - 0.5)
    for s in current:
        if pdf.get_y() + 6.5 > pdf.h - pdf.b_margin:
            pdf.add_page(); draw_hdr(cols, cw, t_fs); pdf.set_font("Helvetica", "", t_fs - 0.5)
        vals = [s["sectionId"], s["courseCode"], s["courseName"], s["credits"], s["days"], s["timeSlot"], s["room"], s["instructor"]]
        for val, lim, (_, align), w in zip(vals, lims, cols, cw):
            pdf.cell(w, 6.5, _clip(val, lim), border=1, align=align)
        pdf.ln(6.5)
    if schedule["advisorComment"]:
        pdf.ln(4); pdf.set_font("Helvetica", "I", 8); pdf.set_text_color(153, 27, 27)
        pdf.multi_cell(pw, 5, _pdf_safe(f"Advisor Comment: {schedule['advisorComment']}"))
    return bytes(pdf.output())


# Render the weekly timetable builder, active waitlists, and filtered course catalog.
@schedule_bp.route("/timetable", methods=["GET"])
def timetable_builder():
    student_id, err = _require_student_id()
    if err:
        return err
    q, dept_f, year_f = request.args.get("q", "").strip(), request.args.get("dept", "").strip().upper(), request.args.get("year", "").strip()
    prof_f, no_thu = request.args.get("instructor", "").strip(), request.args.get("no_thursday", "") == "1"
    conflicts = set(session.pop("conflict_sections", []))

    conn = get_db_connection()
    student = _get_student(conn, student_id)
    if not student:
        conn.close(); return f"Student {student_id} not found.", 404
    schedule = get_or_create_schedule(conn, student_id)
    student_year, current = get_student_year(student), _get_schedule_sections(conn, schedule["scheduleId"])
    reg_ids, reg_codes = {s["sectionId"] for s in current}, {s["courseCode"] for s in current}
    reg_lecs = {s["courseCode"] for s in current if get_section_type(s["sectionId"]) == "LEC"}
    conflicts |= find_internal_clashes(current)
    grid = {slot: {d: [] for d in DAYS} for slot in TIME_SLOTS}
    for s in current:
        for d in split_days(s["days"]):
            if d in grid[map_to_grid_slot(s["timeSlot"])]:
                grid[map_to_grid_slot(s["timeSlot"])][d].append(s)

    all_codes = [r["courseCode"] for r in conn.execute("SELECT DISTINCT courseCode FROM COURSE_SECTIONS ORDER BY courseCode")]
    depts = sorted({extract_department(c) for c in all_codes if extract_department(c)})
    years = sorted({extract_course_year(c) for c in all_codes if extract_course_year(c) is not None})
    profs = [r["instructor"] for r in conn.execute("SELECT DISTINCT instructor FROM COURSE_SECTIONS ORDER BY instructor")]

    sql, params = f"{_SEC_SQL} WHERE 1=1", []
    if q:
        sql += " AND (cs.courseCode LIKE ? OR c.courseName LIKE ? OR cs.instructor LIKE ? OR cs.sectionId LIKE ?)"
        params.extend([f"%{q}%"] * 4)
    if prof_f:
        sql += " AND cs.instructor = ?"; params.append(prof_f)
    if no_thu:
        sql += " AND cs.days NOT LIKE '%Thu%'"
    raw = conn.execute(sql + " ORDER BY cs.courseCode, cs.sectionId", params).fetchall()

    passed = get_passed_course_codes(conn, student_id)
    prereq_map = {}
    for r in conn.execute("SELECT courseCode, requiredCourseCode, relationType FROM COURSE_PREREQUISITES"):
        prereq_map.setdefault(r["courseCode"], []).append((r["requiredCourseCode"], r["relationType"]))
    lec_courses = {r["courseCode"] for r in conn.execute("SELECT DISTINCT courseCode FROM COURSE_SECTIONS WHERE UPPER(sectionId) LIKE '%-LEC-%'")}
    waitlist = conn.execute(
        "SELECT w.*, cs.courseCode, cs.days, cs.timeSlot, c.courseName FROM WAITLIST_ENTRIES w "
        "JOIN COURSE_SECTIONS cs ON w.sectionId = cs.sectionId JOIN COURSES c ON cs.courseCode = c.courseCode "
        "WHERE w.studentId = ? AND w.status IN ('Waiting', 'Offered') ORDER BY w.timestamp DESC",
        (student_id,),
    ).fetchall()
    wl_ids = {w["sectionId"] for w in waitlist}
    conn.close()

    yr_int, available = (int(year_f) if year_f.isdigit() else None), []
    for row in raw:
        s = dict(row)
        d, cy = extract_department(s["courseCode"]), extract_course_year(s["courseCode"])
        if (dept_f and d != dept_f) or (yr_int is not None and cy != yr_int):
            continue
        items = [{"code": rc, "type": rt, "met": rc in passed if rt == "Prerequisite" else (rc in passed or rc in reg_codes)} for rc, rt in prereq_map.get(s["courseCode"], [])]
        missing = [i["code"] for i in items if i["type"] == "Prerequisite" and not i["met"]]
        full, senior = s["enrolledCount"] >= s["capacity"], (cy is not None and cy >= 4 and student_year < 4)
        s.update({
            "department": d, "course_year": cy, "grid_slot": map_to_grid_slot(s["timeSlot"]),
            "is_full": full, "prereq_items": items, "missing_prereqs": missing, "senior_restricted": senior,
            "needs_lec_first": get_section_type(s["sectionId"]) in ("LAB", "TUT") and s["courseCode"] in lec_courses and s["courseCode"] not in reg_lecs,
            "can_drag": not (s["sectionId"] in reg_ids or s["sectionId"] in wl_ids or full or missing or senior),
        })
        available.append(s)

    return render_template(
        "timetable.html", student=student, student_year=student_year, schedule=schedule, current_sections=current,
        total_credits=compute_schedule_credits(current), registered_section_ids=reg_ids, waitlisted_section_ids=wl_ids,
        waitlist_entries=waitlist, available_sections=available, grid=grid, days=DAYS, time_slots=TIME_SLOTS,
        search_query=q, selected_dept=dept_f, selected_year=year_f, selected_instructor=prof_f, no_thursday=no_thu,
        dept_options=depts, year_options=years, instructor_options=profs,
        instructor_all_full=bool(prof_f and available and all(s["is_full"] for s in available)),
        conflict_section_ids=conflicts, travel_warnings=find_travel_warnings(current),
    )


# Export the student's current schedule as a Portrait or Landscape PDF download.
@schedule_bp.route("/timetable/export", methods=["GET"])
def export_schedule_pdf():
    student_id, err = _require_student_id()
    if err:
        return err
    orient = request.args.get("orientation", "portrait").strip().lower()
    orient = orient if orient in ("portrait", "landscape") else "portrait"
    conn = get_db_connection()
    student = _get_student(conn, student_id)
    if not student:
        conn.close(); return f"Student {student_id} not found.", 404
    schedule = get_or_create_schedule(conn, student_id)
    current = _get_schedule_sections(conn, schedule["scheduleId"])
    conn.close()
    if not current:
        flash("Cannot export an empty schedule. Please add at least one course first.", "error")
        return redirect(url_for("schedule.timetable_builder"))
    pdf = build_schedule_pdf(student, schedule, current, compute_schedule_credits(current), orient)
    return Response(pdf, mimetype="application/pdf", headers={"Content-Disposition": f'attachment; filename="schedule_{student_id}_{orient}.pdf"'})


# Validate and add a selected section to the student's schedule.
@schedule_bp.route("/schedule/add", methods=["POST"])
def add_section():
    student_id, err = _require_student_id()
    if err:
        return err
    sec_id = request.form.get("section_id", "").strip()
    conn = get_db_connection()
    student = conn.execute("SELECT * FROM STUDENTS WHERE studentId = ?", (student_id,)).fetchone()
    target = conn.execute(f"{_SEC_SQL} WHERE cs.sectionId = ?", (sec_id,)).fetchone()
    if not student or not target:
        conn.close(); flash("Invalid student or section selected.", "error"); return redirect(url_for("schedule.timetable_builder"))
    schedule = get_or_create_schedule(conn, student_id)
    current = _get_schedule_sections(conn, schedule["scheduleId"])
    ok, msg = validate_add_section(conn, student, current, target)
    if not ok:
        if msg.startswith("Time Clash Detected"):
            clashes = find_clashing_section_ids(current, target)
            if clashes:
                session["conflict_sections"] = clashes + [sec_id]
        conn.close(); flash(msg, "error"); return redirect(url_for("schedule.timetable_builder"))
    conn.execute("INSERT INTO SCHEDULE_SECTIONS (scheduleId, sectionId) VALUES (?, ?)", (schedule["scheduleId"], sec_id))
    conn.execute("UPDATE COURSE_SECTIONS SET enrolledCount = enrolledCount + 1 WHERE sectionId = ?", (sec_id,))
    _reset_if_decided(conn, schedule)
    note = ""
    if get_section_type(sec_id) == "LEC":
        has_extra = conn.execute("SELECT 1 FROM COURSE_SECTIONS WHERE courseCode = ? AND (UPPER(sectionId) LIKE '%-LAB-%' OR UPPER(sectionId) LIKE '%-TUT-%')", (target["courseCode"],)).fetchone()
        if has_extra and not any(s["courseCode"] == target["courseCode"] and get_section_type(s["sectionId"]) in ("LAB", "TUT") for s in current):
            note = f" Reminder: {target['courseCode']} has a lab/tutorial section — please add one as well."
    conn.commit(); conn.close()
    flash(f"Added {sec_id} ({target['courseName']}) to your schedule.{note}", "success")
    return redirect(url_for("schedule.timetable_builder"))


# Remove a section (and its dependent lab/tut if removing a lecture) from the schedule.
@schedule_bp.route("/schedule/remove", methods=["POST"])
def remove_section():
    student_id, err = _require_student_id()
    if err:
        return err
    sec_id = request.form.get("section_id", "").strip()
    conn = get_db_connection()
    schedule = get_or_create_schedule(conn, student_id)
    target = conn.execute("SELECT * FROM COURSE_SECTIONS WHERE sectionId = ?", (sec_id,)).fetchone()
    if not target:
        conn.close(); flash(f"Invalid section {sec_id}.", "error"); return redirect(url_for("schedule.timetable_builder"))
    if conn.execute("DELETE FROM SCHEDULE_SECTIONS WHERE scheduleId = ? AND sectionId = ?", (schedule["scheduleId"], sec_id)).rowcount == 0:
        conn.close(); flash(f"Section {sec_id} is not in your schedule.", "error"); return redirect(url_for("schedule.timetable_builder"))
    conn.execute("UPDATE COURSE_SECTIONS SET enrolledCount = MAX(0, enrolledCount - 1) WHERE sectionId = ?", (sec_id,))
    deps = []
    if get_section_type(sec_id) == "LEC":
        rows = conn.execute("SELECT cs.sectionId FROM SCHEDULE_SECTIONS ss JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId WHERE ss.scheduleId = ? AND cs.courseCode = ?", (schedule["scheduleId"], target["courseCode"])).fetchall()
        for r in rows:
            if conn.execute("DELETE FROM SCHEDULE_SECTIONS WHERE scheduleId = ? AND sectionId = ?", (schedule["scheduleId"], r["sectionId"])).rowcount > 0:
                conn.execute("UPDATE COURSE_SECTIONS SET enrolledCount = MAX(0, enrolledCount - 1) WHERE sectionId = ?", (r["sectionId"],))
                deps.append(r["sectionId"])
    _reset_if_decided(conn, schedule); conn.commit(); conn.close()
    flash(f"Removed {sec_id}{' and dependent section(s) (' + ', '.join(deps) + ')' if deps else ''} from your schedule.", "success")
    return redirect(url_for("schedule.timetable_builder"))


# Add the student to a section's waitlist with a GPA/semester priority score.
@schedule_bp.route("/schedule/waitlist", methods=["POST"])
def join_waitlist():
    student_id, err = _require_student_id()
    if err:
        return err
    sec_id = request.form.get("section_id", "").strip()
    conn = get_db_connection()
    student = conn.execute("SELECT * FROM STUDENTS WHERE studentId = ?", (student_id,)).fetchone()
    if not student or not conn.execute("SELECT 1 FROM COURSE_SECTIONS WHERE sectionId = ?", (sec_id,)).fetchone():
        conn.close(); flash("Invalid student or section.", "error"); return redirect(url_for("schedule.timetable_builder"))
    if conn.execute("SELECT 1 FROM WAITLIST_ENTRIES WHERE studentId = ? AND sectionId = ? AND status IN ('Waiting', 'Offered')", (student_id, sec_id)).fetchone():
        conn.close(); flash(f"You are already on the waitlist for {sec_id}.", "error"); return redirect(url_for("schedule.timetable_builder"))
    score = round((float(student["gpa"]) * 20.0) + (int(student["semester"]) * 2.5), 2)
    conn.execute("INSERT INTO WAITLIST_ENTRIES (entryId, studentId, sectionId, priorityScore, timestamp, status) VALUES (?, ?, ?, ?, ?, 'Waiting')", (f"WL-{uuid.uuid4().hex[:6].upper()}", student_id, sec_id, score, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit(); conn.close()
    flash(f"Joined waitlist for {sec_id} with Priority Score {score}.", "success")
    return redirect(url_for("schedule.timetable_builder"))


# Delete an active waitlist entry belonging to the current student.
@schedule_bp.route("/schedule/waitlist/leave", methods=["POST"])
def leave_waitlist():
    student_id, err = _require_student_id()
    if err:
        return err
    conn = get_db_connection()
    conn.execute("DELETE FROM WAITLIST_ENTRIES WHERE entryId = ? AND studentId = ?", (request.form.get("entry_id", "").strip(), student_id))
    conn.commit(); conn.close()
    flash("Removed from waitlist.", "success")
    return redirect(url_for("schedule.timetable_builder"))


# Verify no clashes and 12-18 credits, then submit the schedule to the advisor.
@schedule_bp.route("/schedule/submit", methods=["POST"])
def submit_schedule():
    student_id, err = _require_student_id()
    if err:
        return err
    conn = get_db_connection()
    schedule = get_or_create_schedule(conn, student_id)
    current = _get_schedule_sections(conn, schedule["scheduleId"])
    clashes = find_internal_clashes(current)
    if clashes:
        session["conflict_sections"] = list(clashes); conn.close()
        flash("Submission Blocked: Please resolve time clashes before submitting your schedule.", "error")
        return redirect(url_for("schedule.timetable_builder"))
    total = compute_schedule_credits(current)
    if not (12 <= total <= 18):
        conn.close()
        flash(f"Submission Blocked: Total registered credits must be between 12 and 18 (Current: {total} Cr).", "error")
        return redirect(url_for("schedule.timetable_builder"))
    conn.execute("UPDATE SCHEDULES SET status = 'Pending', advisorComment = NULL WHERE scheduleId = ?", (schedule["scheduleId"],))
    conn.commit(); conn.close()
    flash("Schedule submitted to Academic Advisor for approval (Status: Pending).", "success")
    return redirect(url_for("schedule.timetable_builder"))