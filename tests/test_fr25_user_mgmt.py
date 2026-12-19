from pathlib import Path
import pytest

from src.app import create_app
from src.database.db import DatabaseConnection, get_db_connection

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "src" / "database" / "schema.sql"
TEST_2FA = "246810"


@pytest.fixture()
def app_ctx(tmp_path, monkeypatch):
    # Set a known 2FA code for tests and isolate SQLite inside pytest's temporary folder
    monkeypatch.setenv("ADMIN_2FA_CODE", TEST_2FA)
    prev_db = DatabaseConnection().db_path
    db_file = tmp_path / "fr25_test.db"

    app = create_app("testing", test_config={"DB_PATH": str(db_file)})

    # Build fresh tables from schema.sql and seed minimal accounts for FR-25 tests
    conn = get_db_connection()
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.executemany(
        "INSERT INTO USERS (userId, name, email, password, role) VALUES (?, ?, ?, ?, ?)",
        [
            ("u-admin", "Admin User", "admin@zc.edu", "admin123", "SystemAdmin"),
            ("u-adv1", "Dr. One", "adv1@zc.edu", "adv123", "AcademicAdvisor"),
            ("u-adv2", "Dr. Two", "adv2@zc.edu", "adv123", "AcademicAdvisor"),
            ("u-stu1", "Ali Hassan", "ali@zc.edu", "stu123", "Student"),
        ],
    )
    conn.executemany(
        "INSERT INTO ACADEMIC_ADVISORS (advisorId, userId, department) VALUES (?, ?, ?)",
        [("ADV01", "u-adv1", "CSAI"), ("ADV02", "u-adv2", "DSAI")],
    )
    conn.execute(
        """
        INSERT INTO STUDENTS (studentId, userId, advisorId, major, semester, gpa, cgpa, completedCredits)
        VALUES ('STU01', 'u-stu1', 'ADV01', 'CSAI', 3, 3.20, 3.30, 45)
        """
    )
    conn.commit()
    conn.close()

    try:
        yield app, app.test_client()
    finally:
        # Restore the previous DB path so other test files are not affected
        DatabaseConnection.reset_instance(prev_db)


def _login_as(client, user_id, role, email, name="Tester"):
    # Inject a fake logged-in session to test role authorization directly
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["role"] = role
        sess["email"] = email
        sess["name"] = name


def test_access_control(app_ctx):
    # Anonymous users must be redirected/401; non-admin roles must receive 403
    _, client = app_ctx
    assert client.get("/admin/users").status_code == 302
    assert client.get("/api/admin/users").status_code == 401

    _login_as(client, "u-stu1", "Student", "ali@zc.edu")
    assert client.get("/admin/users").status_code == 403
    assert client.get("/api/admin/users").status_code == 403

    _login_as(client, "u-adv1", "AcademicAdvisor", "adv1@zc.edu")
    assert client.get("/admin/users").status_code == 403


def test_2fa_enforced_and_audited(app_ctx):
    # Wrong 2FA code must block the action with 403 and log a DENIED event in AUDIT_LOGS
    _, client = app_ctx
    _login_as(client, "u-admin", "SystemAdmin", "admin@zc.edu")

    resp = client.post(
        "/api/admin/users/students",
        json={
            "studentId": "STU99",
            "name": "No 2FA",
            "email": "no2fa@zc.edu",
            "password": "password123",
            "advisorId": "ADV01",
            "major": "CSAI",
            "semester": 1,
            "gpa": 0,
            "cgpa": 0,
            "completedCredits": 0,
            "two_fa_code": "000000",
        },
    )
    assert resp.status_code == 403

    conn = get_db_connection()
    log = conn.execute(
        "SELECT action, status FROM AUDIT_LOGS WHERE action = 'ADMIN_STUDENT_ADD'"
    ).fetchone()
    conn.close()
    assert log is not None
    assert log["status"] == "DENIED"


def test_student_crud_lifecycle_and_notifications(app_ctx):
    # Cover add, list (without password leak), edit with advisor reassignment, and delete
    _, client = app_ctx
    _login_as(client, "u-admin", "SystemAdmin", "admin@zc.edu")

    # 1. Add a new student
    resp = client.post(
        "/api/admin/users/students",
        json={
            "studentId": "STU02",
            "name": "Sara Adel",
            "email": "sara@zc.edu",
            "password": "secret123",
            "advisorId": "ADV01",
            "major": "CSAI",
            "semester": 2,
            "gpa": 3.5,
            "cgpa": 3.6,
            "completedCredits": 30,
            "two_fa_code": TEST_2FA,
        },
    )
    assert resp.status_code == 201

    # 2. Ensure the listing API never exposes passwords
    listing = client.get("/api/admin/users").get_json()
    assert all("password" not in s for s in listing["students"])
    assert any(s["studentId"] == "STU02" for s in listing["students"])

    # 3. Edit student and switch advisor without sending a new password
    resp = client.put(
        "/api/admin/users/students/STU02",
        json={
            "name": "Sara A.",
            "email": "sara@zc.edu",
            "advisorId": "ADV02",
            "major": "DSAI",
            "semester": 3,
            "gpa": 3.7,
            "cgpa": 3.65,
            "completedCredits": 45,
            "two_fa_code": TEST_2FA,
        },
    )
    assert resp.status_code == 200

    # Verify old password was preserved and notifications were generated (2 on add + 3 on reassign)
    conn = get_db_connection()
    row = conn.execute(
        "SELECT u.password, s.advisorId, s.major FROM USERS u JOIN STUDENTS s ON u.userId = s.userId WHERE s.studentId = 'STU02'"
    ).fetchone()
    assert row["password"] == "secret123"
    assert row["advisorId"] == "ADV02"
    assert row["major"] == "DSAI"
    notifs = conn.execute("SELECT COUNT(*) AS cnt FROM NOTIFICATIONS").fetchone()["cnt"]
    assert notifs >= 4
    conn.close()

    # 4. Delete the student
    resp = client.delete(
        "/api/admin/users/students/STU02",
        json={"two_fa_code": TEST_2FA},
    )
    assert resp.status_code == 200


def test_student_validation_no_orphan_user(app_ctx):
    # Invalid advisorId must fail cleanly (400) without creating a stray row in USERS
    _, client = app_ctx
    _login_as(client, "u-admin", "SystemAdmin", "admin@zc.edu")

    resp = client.post(
        "/api/admin/users/students",
        json={
            "studentId": "STU77",
            "name": "Bad Advisor",
            "email": "badadv@zc.edu",
            "password": "secret123",
            "advisorId": "ADV_NONE",
            "major": "CSAI",
            "semester": 2,
            "gpa": 3.0,
            "cgpa": 3.0,
            "completedCredits": 12,
            "two_fa_code": TEST_2FA,
        },
    )
    assert resp.status_code == 400

    conn = get_db_connection()
    orphan = conn.execute("SELECT 1 FROM USERS WHERE email = 'badadv@zc.edu'").fetchone()
    conn.close()
    assert orphan is None


def test_advisor_crud_and_delete_protection(app_ctx):
    # Cover advisor add/edit/delete and make sure deletion fails cleanly when referenced
    _, client = app_ctx
    _login_as(client, "u-admin", "SystemAdmin", "admin@zc.edu")

    # Deleting an advisor who still has assigned students must return 409
    resp = client.delete("/api/admin/users/advisors/ADV01", json={"two_fa_code": TEST_2FA})
    assert resp.status_code == 409

    # Add a new advisor
    resp = client.post(
        "/api/admin/users/advisors",
        json={
            "advisorId": "ADV03",
            "name": "Dr. Three",
            "email": "adv3@zc.edu",
            "password": "advpassword",
            "department": "SWEN",
            "two_fa_code": TEST_2FA,
        },
    )
    assert resp.status_code == 201

    # Edit advisor details
    resp = client.put(
        "/api/admin/users/advisors/ADV03",
        json={
            "name": "Dr. Three Updated",
            "email": "adv3@zc.edu",
            "department": "CSAI",
            "two_fa_code": TEST_2FA,
        },
    )
    assert resp.status_code == 200

    # Deleting an unassigned advisor with no log references must succeed
    resp = client.delete("/api/admin/users/advisors/ADV03", json={"two_fa_code": TEST_2FA})
    assert resp.status_code == 200

    # Deleting an advisor referenced in ADVISOR_REASSIGNMENT_LOG must return 409
    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO ADVISOR_REASSIGNMENT_LOG (logId, studentId, oldAdvisorId, newAdvisorId, reassignedBy, reason, reassignedAt)
        VALUES ('log-1', 'STU01', 'ADV02', 'ADV01', 'u-admin', 'Test', '2026-12-19 10:00:00')
        """
    )
    conn.commit()
    conn.close()
    resp = client.delete("/api/admin/users/advisors/ADV02", json={"two_fa_code": TEST_2FA})
    assert resp.status_code == 409