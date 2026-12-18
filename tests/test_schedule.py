import os
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import database.db as db_module
from app import app


class TestScheduleTrack2(unittest.TestCase):
    def setUp(self):
        self.original_db_path = db_module.DB_PATH
        fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        db_module.DB_PATH = self.temp_db_path

        conn = db_module.get_db_connection()
        schema_path = os.path.join(SRC_DIR, "database", "schema.sql")
        seed_path = os.path.join(SRC_DIR, "database", "seed.sql")
        with open(schema_path, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        with open(seed_path, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
        conn.close()

        app.config["TESTING"] = True
        self.client = app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "USR-STU-01"
            sess["name"] = "Youssef Ahmed"
            sess["role"] = "Student"
            sess["studentId"] = "202400101"

    def tearDown(self):
        db_module.DB_PATH = self.original_db_path
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)

    def test_timetable_page_loads(self):
        res = self.client.get("/timetable?student_id=202400101")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Weekly Timetable Grid", res.data)

    def test_add_valid_section(self):
        res = self.client.post(
            "/schedule/add",
            data={"student_id": "202400101", "section_id": "CSAI301-LEC-01"},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Added CSAI301-LEC-01", res.data)

    def test_time_clash_detection(self):
        res = self.client.post(
            "/schedule/add",
            data={"student_id": "202400101", "section_id": "CSAI205-LEC-01"},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Time Clash Detected", res.data)

    def test_prerequisite_not_met(self):
        res = self.client.post(
            "/schedule/add",
            data={"student_id": "202400101", "section_id": "DSAI308-LEC-01"},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Prerequisite Not Met", res.data)

    def test_corequisite_lab_before_lecture(self):
        res = self.client.post(
            "/schedule/add",
            data={"student_id": "202400101", "section_id": "CSAI301-LAB-04"},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Corequisite Rule", res.data)

    def test_full_section_and_join_waitlist(self):
        add_res = self.client.post(
            "/schedule/add",
            data={"student_id": "202400101", "section_id": "CSAI203-LAB-01"},
            follow_redirects=True,
        )
        self.assertIn(b"is full", add_res.data)

        wl_res = self.client.post(
            "/schedule/waitlist",
            data={"student_id": "202400101", "section_id": "CSAI203-LAB-01"},
            follow_redirects=True,
        )
        self.assertIn(b"Joined waitlist for CSAI203-LAB-01", wl_res.data)

    def test_credit_limits_and_submit(self):
        low_res = self.client.post(
            "/schedule/submit",
            data={"student_id": "202400101"},
            follow_redirects=True,
        )
        self.assertIn(b"Submission Blocked", low_res.data)

        valid_sections = [
            "CSAI301-LEC-01",
            "MATH105-LEC-01",
            "SCH201-LEC-01",
            "SCH244-LEC-01",
            "SCH261-LEC-01",
        ]
        for sec_id in valid_sections:
            self.client.post(
                "/schedule/add",
                data={"student_id": "202400101", "section_id": sec_id},
            )

        over_res = self.client.post(
            "/schedule/add",
            data={"student_id": "202400101", "section_id": "SCH260-LEC-01"},
            follow_redirects=True,
        )
        self.assertIn(b"Credit Limit Exceeded", over_res.data)

        submit_res = self.client.post(
            "/schedule/submit",
            data={"student_id": "202400101"},
            follow_redirects=True,
        )
        self.assertIn(b"Status: Pending", submit_res.data)


if __name__ == "__main__":
    unittest.main()