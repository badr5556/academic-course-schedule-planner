import os, sys, tempfile, unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import src.database.db as db_module
from src.app import app
from src.controllers.schedule_controller import find_travel_warnings, map_to_grid_slot


class TestScheduleTrack2(unittest.TestCase):
    # Create an isolated temporary SQLite database seeded with schema.sql and seed.sql.
    def setUp(self):
        self.orig_db = db_module.DatabaseConnection().db_path
        fd, self.tmp_db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        db_module.DatabaseConnection().db_path = self.tmp_db
        conn = db_module.get_db_connection()
        for fname in ("schema.sql", "seed.sql"):
            with open(os.path.join(ROOT_DIR, "src", "database", fname), "r", encoding="utf-8") as f:
                conn.executescript(f.read())
        conn.commit(); conn.close()
        app.config["TESTING"] = True
        self.client = app.test_client()
        self._login("USR-STU-01", "Youssef Ahmed", "202400101")

    # Restore original database path and delete the temporary test database file.
    def tearDown(self):
        db_module.DatabaseConnection().db_path = self.orig_db
        if os.path.exists(self.tmp_db):
            os.remove(self.tmp_db)

    # Populate the Flask test client session to simulate a logged-in student.
    def _login(self, uid, name, sid):
        with self.client.session_transaction() as s:
            s.update({"user_id": uid, "name": name, "role": "Student", "studentId": sid})

    # Helper to POST a section addition request and follow the redirect.
    def _add(self, sec_id):
        return self.client.post("/schedule/add", data={"section_id": sec_id}, follow_redirects=True)

    # Insert a row safely while auto-filling any required NOT NULL/PK text columns.
    def _insert(self, table, **data):
        conn = db_module.get_db_connection()
        try:
            for _, name, ctype, notnull, dflt, pk in conn.execute(f"PRAGMA table_info({table})"):
                if name not in data and (pk or notnull) and dflt is None and not (pk and "INT" in ctype.upper()):
                    data[name] = f"TST-{name}-1"
            conn.execute(f"INSERT INTO {table} ({', '.join(data)}) VALUES ({', '.join('?' * len(data))})", tuple(data.values()))
            conn.commit()
        finally:
            conn.close()

    # Helper to insert a mock course section on Thursday evening for testing.
    def _add_sec(self, sec_id, code, room="G50", prof="Dr. Test", cap=30, enrolled=0, slot="08:00 PM - 10:00 PM"):
        self._insert("COURSE_SECTIONS", sectionId=sec_id, courseCode=code, days="Thu", timeSlot=slot, room=room, instructor=prof, capacity=cap, enrolledCount=enrolled)

    # Verify GET /timetable returns HTTP 200 and renders the grid heading.
    def test_timetable_page_loads(self):
        res = self.client.get("/timetable")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Weekly Timetable Grid", res.data)

    # Verify adding an eligible section succeeds and flashes confirmation.
    def test_add_valid_section(self):
        self.assertIn(b"Added CSAI301-LEC-01", self._add("CSAI301-LEC-01").data)

    # Verify overlapping sections are rejected and marked with conflict styling.
    def test_time_clash_detection(self):
        res = self._add("CSAI205-LEC-01")
        self.assertIn(b"Time Clash Detected", res.data)
        self.assertIn(b"sec-conflict", res.data)

    # Verify enrolling without passing a required prerequisite is blocked.
    def test_prerequisite_not_met(self):
        self.assertIn(b"Prerequisite Not Met", self._add("DSAI308-LEC-01").data)

    # Verify a lab section cannot be added before its corresponding lecture.
    def test_corequisite_lab_before_lecture(self):
        self.assertIn(b"Corequisite Rule", self._add("CSAI301-LAB-04").data)

    # Verify full sections block direct enrollment and allow joining the waitlist.
    def test_full_section_and_join_waitlist(self):
        self.assertIn(b"is full", self._add("CSAI203-LAB-01").data)
        wl = self.client.post("/schedule/waitlist", data={"section_id": "CSAI203-LAB-01"}, follow_redirects=True)
        self.assertIn(b"Joined waitlist for CSAI203-LAB-01", wl.data)

    # Verify 12-18 credit limits on add/submit and status transition to Pending.
    def test_credit_limits_and_submit(self):
        self.assertIn(b"Submission Blocked", self.client.post("/schedule/submit", follow_redirects=True).data)
        for sec_id in ("CSAI301-LEC-01", "MATH105-LEC-01", "SCH201-LEC-01", "SCH244-LEC-01", "SCH261-LEC-01"):
            self._add(sec_id)
        self.assertIn(b"Credit Limit Exceeded", self._add("SCH260-LEC-01").data)
        self.assertIn(b"Status: Pending", self.client.post("/schedule/submit", follow_redirects=True).data)

    # Verify duplicate sections and second LEC sections of the same course are blocked.
    def test_duplicate_course_and_section_blocked(self):
        self._insert("COURSES", courseCode="DUP101", courseName="Dup Test", credits=3)
        self._add_sec("DUP101-LEC-01", "DUP101", "G98")
        self._add_sec("DUP101-LEC-99", "DUP101", "G99", slot="06:00 PM - 08:00 PM")
        self.assertIn(b"Added DUP101-LEC-01", self._add("DUP101-LEC-01").data)
        self.assertIn(b"Duplicate Course", self._add("DUP101-LEC-01").data)
        self.assertIn(b"Duplicate Course", self._add("DUP101-LEC-99").data)

    # Verify grade D fails the prerequisite check while grade C passes it.
    def test_prerequisite_requires_grade_c_or_higher(self):
        self._insert("COURSES", courseCode="TST201", courseName="Base", credits=3)
        self._insert("COURSES", courseCode="TST301", courseName="Adv", credits=3)
        self._insert("COURSE_PREREQUISITES", courseCode="TST301", requiredCourseCode="TST201", relationType="Prerequisite")
        self._insert("ACADEMIC_RECORDS", studentId="202400101", courseCode="TST201", grade="D")
        self._add_sec("TST301-LEC-01", "TST301")
        self.assertIn(b"Prerequisite Not Met", self._add("TST301-LEC-01").data)
        conn = db_module.get_db_connection()
        conn.execute("UPDATE ACADEMIC_RECORDS SET grade = 'C' WHERE studentId = '202400101' AND courseCode = 'TST201'")
        conn.commit(); conn.close()
        self.assertIn(b"Added TST301-LEC-01", self._add("TST301-LEC-01").data)

    # Verify PDF export blocks empty schedules and outputs valid Portrait/Landscape PDFs.
    def test_export_pdf_empty_and_non_empty(self):
        self._login("USR-STU-02", "Ziad Mohamed", "202400102")
        self.assertIn(b"enable PDF export", self.client.get("/timetable").data)
        self.assertIn(b"Cannot export an empty schedule", self.client.get("/timetable/export", follow_redirects=True).data)
        self._login("USR-STU-01", "Youssef Ahmed", "202400101")
        for orient in ("portrait", "landscape"):
            res = self.client.get(f"/timetable/export?orientation={orient}")
            self.assertEqual((res.status_code, res.mimetype), (200, "application/pdf"))
            self.assertTrue(res.data.startswith(b"%PDF"))

    # Verify unauthenticated requests to /timetable/export redirect to /login.
    def test_export_requires_auth(self):
        res = app.test_client().get("/timetable/export")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.headers.get("Location", ""))

    # Verify empty search messaging, year filter, and all-full instructor notice.
    def test_filters_and_instructor_all_full(self):
        self.assertIn(b"No courses found", self.client.get("/timetable?q=ZZZZ_NOT_FOUND").data)
        yr = self.client.get("/timetable?year=3")
        self.assertIn(b"CSAI301-LEC-01", yr.data)
        self.assertNotIn(b"MATH105-LEC-01", yr.data)
        conn = db_module.get_db_connection()
        prof = conn.execute("SELECT instructor FROM COURSE_SECTIONS LIMIT 1").fetchone()["instructor"]
        conn.execute("UPDATE COURSE_SECTIONS SET enrolledCount = capacity WHERE instructor = ?", (prof,))
        conn.commit(); conn.close()
        self.assertIn(b"All sections for this instructor are currently full", self.client.get("/timetable", query_string={"instructor": prof}).data)

    # Verify removing a section not in the schedule never decrements enrolledCount.
    def test_remove_nonexistent_section_does_not_decrement_count(self):
        self._insert("COURSES", courseCode="RMV101", courseName="Remove Test", credits=3)
        self._add_sec("RMV101-LEC-01", "RMV101", "G70", "Dr. Safe", 30, 5)
        self.assertIn(b"not in your schedule", self.client.post("/schedule/remove", data={"section_id": "RMV101-LEC-01"}, follow_redirects=True).data)
        conn = db_module.get_db_connection()
        cnt = conn.execute("SELECT enrolledCount FROM COURSE_SECTIONS WHERE sectionId = 'RMV101-LEC-01'").fetchone()["enrolledCount"]
        conn.close()
        self.assertEqual(cnt, 5)

    # Verify evening slots map properly and Year-4 courses block non-senior students.
    def test_senior_course_restriction_and_evening_slots(self):
        self.assertEqual(map_to_grid_slot("06:00 PM - 08:00 PM"), "06:00 PM - 08:00 PM")
        self.assertEqual(map_to_grid_slot("08:00 PM - 10:00 PM"), "08:00 PM - 10:00 PM")
        self._insert("COURSES", courseCode="CSAI499", courseName="Senior Project", credits=3)
        self._add_sec("CSAI499-LEC-01", "CSAI499", "G88", "Dr. Senior", 20, 0)
        self.assertIn(b"Senior (Year 4)", self._add("CSAI499-LEC-01").data)

    # Verify short-gap warnings trigger only for back-to-back classes in different rooms.
    def test_travel_time_warning_helper(self):
        tight = [
            {"sectionId": "SEC-1", "days": "Mon", "timeSlot": "10:00 AM - 11:00 AM", "room": "G10"},
            {"sectionId": "SEC-2", "days": "Mon", "timeSlot": "11:05 AM - 12:00 PM", "room": "F20"},
        ]
        self.assertIn("5 min", find_travel_warnings(tight)[0])
        self.assertEqual(find_travel_warnings([tight[0], dict(tight[1], room="G10")]), [])


if __name__ == "__main__":
    unittest.main()