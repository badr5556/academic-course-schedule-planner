import pytest
import src.database.db as db_module
import src.database.seed as seed_module
from src.app import create_app
from src.controllers.admin_controller import AdminController


@pytest.fixture
def test_app(tmp_path):
    original_db_path = db_module.DB_PATH
    original_seed_db_path = seed_module.DB_PATH
    temp_db = str(tmp_path / "test_admin.db")

    db_module.DB_PATH = temp_db
    seed_module.DB_PATH = temp_db
    seed_module.init_db()

    app = create_app()
    app.config["TESTING"] = True
    try:
        yield app
    finally:
        db_module.DB_PATH = original_db_path
        seed_module.DB_PATH = original_seed_db_path


def _login_admin(client):
    with client.session_transaction() as sess:
        sess["user_id"] = "ADM-TEST"
        sess["role"] = "SystemAdmin"


def _pop_flash(client):
    with client.session_transaction() as sess:
        flashes = sess.pop("_flashes", [])
    assert flashes, "Expected a flash message"
    return flashes[-1]


def test_admin_routes_require_admin_role(test_app):
    client = test_app.test_client()

    post_endpoints = [
        "/admin/courses/add",
        "/admin/courses/delete",
        "/admin/sections/add",
        "/admin/sections/delete",
    ]

    # Unauthenticated users must be redirected to login
    assert client.get("/admin").status_code == 302
    for endpoint in post_endpoints:
        assert client.post(endpoint, data={}).status_code == 302

    # Non-admin role (Student) must receive 403 Forbidden
    with client.session_transaction() as sess:
        sess["user_id"] = "STU-TEST"
        sess["role"] = "Student"

    assert client.get("/admin").status_code == 403
    for endpoint in post_endpoints:
        assert client.post(endpoint, data={}).status_code == 403


def test_admin_add_and_delete_course(test_app):
    client = test_app.test_client()
    _login_admin(client)

    # Add valid course (lowercase code should be normalized to uppercase)
    res = client.post(
        "/admin/courses/add",
        data={"courseCode": "tst901", "courseName": "Unit Test Course", "credits": "3"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert "/admin" in res.headers["Location"]
    cat, msg = _pop_flash(client)
    assert cat == "success"
    assert "TST901" in msg

    courses, _ = AdminController.get_catalog_overview()
    assert any(row["courseCode"] == "TST901" for row in courses)

    # Duplicate course rejected
    client.post(
        "/admin/courses/add",
        data={"courseCode": "TST901", "courseName": "Duplicate", "credits": "3"},
    )
    cat, msg = _pop_flash(client)
    assert cat == "error"
    assert "already exists" in msg

    # Invalid credits rejected
    for bad_credits in ("0", "7", "abc"):
        client.post(
            "/admin/courses/add",
            data={"courseCode": "TST909", "courseName": "Bad Credits", "credits": bad_credits},
        )
        cat, msg = _pop_flash(client)
        assert cat == "error"
        assert "Credits" in msg

    # Delete course succeeds
    client.post("/admin/courses/delete", data={"courseCode": "tst901"})
    cat, msg = _pop_flash(client)
    assert cat == "success"
    assert "deleted successfully" in msg

    courses, _ = AdminController.get_catalog_overview()
    assert all(row["courseCode"] != "TST901" for row in courses)

    # Deleting non-existent course fails cleanly
    client.post("/admin/courses/delete", data={"courseCode": "TST901"})
    cat, msg = _pop_flash(client)
    assert cat == "error"
    assert "not found" in msg


def test_admin_section_conflict_prevention(test_app):
    client = test_app.test_client()
    _login_admin(client)

    ok, _ = AdminController.add_course("TST902", "Conflict Test Course", 3)
    assert ok

    # Base section
    client.post(
        "/admin/sections/add",
        data={
            "sectionId": "TST902-01",
            "courseCode": "TST902",
            "days": "Sun/Tue",
            "timeSlot": "10:00 - 11:30",
            "room": "TEST-RM-901",
            "instructor": "Dr. Unit Alpha",
            "capacity": "30",
        },
    )
    cat, msg = _pop_flash(client)
    assert cat == "success"
    assert "TST902-01" in msg

    # Instructor conflict: shared day (Tue), overlapping time, case-insensitive match
    client.post(
        "/admin/sections/add",
        data={
            "sectionId": "TST902-02",
            "courseCode": "TST902",
            "days": "Tue/Thu",
            "timeSlot": "11:00 - 12:30",
            "room": "TEST-RM-902",
            "instructor": "dr. unit alpha",
            "capacity": "25",
        },
    )
    cat, msg = _pop_flash(client)
    assert cat == "error"
    assert "Instructor Conflict" in msg

    # Room conflict: shared day (Sun), overlapping time, case-insensitive room
    client.post(
        "/admin/sections/add",
        data={
            "sectionId": "TST902-03",
            "courseCode": "TST902",
            "days": "Sun",
            "timeSlot": "10:30 - 12:00",
            "room": "test-rm-901",
            "instructor": "Dr. Unit Beta",
            "capacity": "25",
        },
    )
    cat, msg = _pop_flash(client)
    assert cat == "error"
    assert "Room Conflict" in msg

    # Back-to-back non-overlapping slot on the same day should succeed
    client.post(
        "/admin/sections/add",
        data={
            "sectionId": "TST902-04",
            "courseCode": "TST902",
            "days": "Sun/Tue",
            "timeSlot": "11:30 - 13:00",
            "room": "TEST-RM-901",
            "instructor": "Dr. Unit Alpha",
            "capacity": "25",
        },
    )
    cat, _ = _pop_flash(client)
    assert cat == "success"

    # Same time & room on different days should succeed
    client.post(
        "/admin/sections/add",
        data={
            "sectionId": "TST902-05",
            "courseCode": "TST902",
            "days": "Mon/Wed",
            "timeSlot": "10:00 - 11:30",
            "room": "TEST-RM-901",
            "instructor": "Dr. Unit Alpha",
            "capacity": "25",
        },
    )
    cat, _ = _pop_flash(client)
    assert cat == "success"

    # Delete section
    client.post("/admin/sections/delete", data={"sectionId": "tst902-01"})
    cat, msg = _pop_flash(client)
    assert cat == "success"
    assert "deleted successfully" in msg

    _, sections = AdminController.get_catalog_overview()
    assert all(row["sectionId"] != "TST902-01" for row in sections)


def test_admin_section_validation_and_12h_overlap(test_app):
    ok, _ = AdminController.add_course("TST903", "Format Test Course", 3)
    assert ok

    # Invalid capacities rejected
    for bad_cap in ("0", "abc"):
        ok, msg = AdminController.add_section(
            "TST903-BAD", "TST903", "Mon/Wed", "09:00 - 10:30", "TEST-RM-903", "Dr. Unit Gamma", bad_cap
        )
        assert not ok
        assert "Capacity" in msg

    # Non-existent course rejected
    ok, msg = AdminController.add_section(
        "NOPE-01", "NOPE999", "Mon/Wed", "09:00 - 10:30", "TEST-RM-903", "Dr. Unit Gamma", 20
    )
    assert not ok
    assert "does not exist" in msg

    # 12-hour format section added
    ok, _ = AdminController.add_section(
        "TST903-01", "TST903", "Mon/Wed", "01:00 PM - 02:30 PM", "TEST-RM-903", "Dr. Unit Gamma", 20
    )
    assert ok

    # Duplicate section ID rejected even without day/time overlap
    ok, msg = AdminController.add_section(
        "TST903-01", "TST903", "Thu", "08:00 - 09:00", "TEST-RM-909", "Dr. Unit Delta", 20
    )
    assert not ok
    assert "already exists" in msg

    # 24-hour slot overlapping the 12-hour slot in the same room must trigger conflict
    ok, msg = AdminController.add_section(
        "TST903-02", "TST903", "Wed", "13:30 - 15:00", "TEST-RM-903", "Dr. Unit Epsilon", 20
    )
    assert not ok
    assert "Room Conflict" in msg

    # Delete section and verify second delete fails
    ok, msg = AdminController.delete_section("TST903-01")
    assert ok
    assert "deleted successfully" in msg

    ok, msg = AdminController.delete_section("TST903-01")
    assert not ok
    assert "not found" in msg