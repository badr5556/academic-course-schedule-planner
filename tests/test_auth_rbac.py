import pytest
from src.app import create_app
from src.database import db as db_module
from src.database import seed as seed_module
from src.controllers.track1_controller import ADMIN_2FA_CODE, MAX_FAILED_ATTEMPTS
from src.models.track1_models import User


@pytest.fixture
def test_app(tmp_path):
    original_db_path = db_module.DB_PATH
    original_seed_db_path = seed_module.DB_PATH
    temp_db = str(tmp_path / "test_auth_rbac.db")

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


def _get_seeded_user(role):
    conn = db_module.get_db_connection()
    try:
        row = conn.execute(
            "SELECT email FROM USERS WHERE role = ? LIMIT 1", (role,)
        ).fetchone()
    finally:
        conn.close()
    assert row is not None, f"No seeded user found for role: {role}"
    return User.get_by_email(row["email"])


# 1. Test blocking unauthenticated access to protected routes and APIs
def test_unauthenticated_access_blocked(test_app):
    client = test_app.test_client()

    gpa_res = client.get("/gpa")
    assert gpa_res.status_code == 302
    assert "/login" in gpa_res.headers["Location"]

    admin_res = client.get("/admin")
    assert admin_res.status_code == 302
    assert "/login" in admin_res.headers["Location"]

    api_res = client.post("/api/gpa/simulate", json={"planned_courses": []})
    assert api_res.status_code == 401
    assert api_res.get_json()["error"] == "Authentication required"


# 2. Test IDOR prevention (student cannot access or simulate another student's data)
def test_idor_prevention_on_gpa_api(test_app):
    student = _get_seeded_user("Student")
    client = test_app.test_client()

    login_res = client.post(
        "/login",
        data={"email": student.email, "password": student.password},
        follow_redirects=False,
    )
    assert login_res.status_code == 302

    # Attempting to pass another student's ID must return 403 Forbidden
    idor_res = client.post(
        "/api/gpa/simulate",
        json={
            "student_id": "999999999",
            "planned_courses": [{"courseCode": "CSAI 203", "credits": 3, "grade": "A"}],
        },
    )
    assert idor_res.status_code == 403

    # Using the logged-in student's own session must succeed with 200 OK
    own_res = client.post(
        "/api/gpa/simulate",
        json={
            "planned_courses": [{"courseCode": "CSAI 203", "credits": 3, "grade": "A"}],
        },
    )
    assert own_res.status_code == 200
    body = own_res.get_json()
    assert "termGpa" in body
    assert "projectedCgpa" in body


# 3. Test SystemAdmin 2FA verification and account lockout after failed attempts
def test_admin_2fa_and_account_lockout(test_app):
    admin = _get_seeded_user("SystemAdmin")

    # (a) Admin login without 2FA code prompts for 2FA
    client_no_2fa = test_app.test_client()
    res_missing = client_no_2fa.post(
        "/login",
        data={"email": admin.email, "password": admin.password, "two_fa_code": ""},
    )
    assert res_missing.status_code == 200
    assert b"Admin 2FA code required" in res_missing.data

    # (b) Invalid 2FA code is rejected
    res_wrong_2fa = client_no_2fa.post(
        "/login",
        data={"email": admin.email, "password": admin.password, "two_fa_code": "000000"},
    )
    assert res_wrong_2fa.status_code == 200
    assert b"Invalid 2FA code" in res_wrong_2fa.data

    # (c) Valid admin credentials + valid 2FA code redirects to /admin
    client_valid = test_app.test_client()
    res_ok = client_valid.post(
        "/login",
        data={
            "email": admin.email,
            "password": admin.password,
            "two_fa_code": ADMIN_2FA_CODE,
        },
        follow_redirects=False,
    )
    assert res_ok.status_code == 302
    assert "/admin" in res_ok.headers["Location"]

    # (d) Account locks temporarily after MAX_FAILED_ATTEMPTS failed logins
    client_lockout = test_app.test_client()
    for _ in range(MAX_FAILED_ATTEMPTS):
        client_lockout.post(
            "/login",
            data={"email": admin.email, "password": "wrong-password"},
        )
    locked_res = client_lockout.post(
        "/login",
        data={"email": admin.email, "password": admin.password, "two_fa_code": ADMIN_2FA_CODE},
    )
    assert b"Account temporarily locked" in locked_res.data


# 4. Test RBAC enforcement for SystemAdmin and Student routes
def test_rbac_admin_portal_permissions(test_app):
    student = _get_seeded_user("Student")
    admin = _get_seeded_user("SystemAdmin")

    # Student attempting to access /admin must receive 403 Forbidden
    student_client = test_app.test_client()
    student_client.post(
        "/login",
        data={"email": student.email, "password": student.password},
    )
    forbidden_res = student_client.get("/admin")
    assert forbidden_res.status_code == 403

    # SystemAdmin accessing /admin must receive 200 OK
    admin_client = test_app.test_client()
    admin_client.post(
        "/login",
        data={
            "email": admin.email,
            "password": admin.password,
            "two_fa_code": ADMIN_2FA_CODE,
        },
    )
    allowed_res = admin_client.get("/admin")
    assert allowed_res.status_code == 200
    assert b"SystemAdmin Portal" in allowed_res.data

    # SystemAdmin attempting to use student-only GPA API must receive 403 Forbidden
    admin_gpa_api = admin_client.post("/api/gpa/simulate", json={"planned_courses": []})
    assert admin_gpa_api.status_code == 403