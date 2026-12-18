import os


def _clear_session(client):
    with client.session_transaction() as sess:
        sess.clear()


# 1. FR-21: Admin 2FA required, lockout after 3 failed attempts, and valid login
def test_admin_2fa_and_lockout(client):
    _clear_session(client)
    valid_code = os.environ.get("ADMIN_2FA_CODE", "246810")

    # Missing 2FA code should require 2FA and stay on login page
    res_no_2fa = client.post(
        "/login",
        data={
            "email": "admin@zewailcity.edu.eg",
            "password": "admin123",
            "two_fa_code": "",
        },
        follow_redirects=True,
    )
    assert res_no_2fa.status_code == 200
    assert b"2FA" in res_no_2fa.data

    # 3 wrong 2FA attempts should trigger lockout
    for _ in range(3):
        client.post(
            "/login",
            data={
                "email": "admin@zewailcity.edu.eg",
                "password": "admin123",
                "two_fa_code": "000000",
            },
            follow_redirects=True,
        )

    res_locked = client.post(
        "/login",
        data={
            "email": "admin@zewailcity.edu.eg",
            "password": "admin123",
            "two_fa_code": valid_code,
        },
        follow_redirects=True,
    )
    assert b"locked" in res_locked.data.lower()

    # Fresh session with valid 2FA should succeed and redirect
    _clear_session(client)
    res_ok = client.post(
        "/login",
        data={
            "email": "admin@zewailcity.edu.eg",
            "password": "admin123",
            "two_fa_code": valid_code,
        },
        follow_redirects=False,
    )
    assert res_ok.status_code == 302


# 2. Protected /admin route blocks unauthenticated users and students
def test_admin_route_protected(client):
    _clear_session(client)
    unauth = client.get("/admin", follow_redirects=False)
    assert unauth.status_code in (302, 401, 403)

    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = "USR-STU-01"
        sess["name"] = "Youssef Ahmed"
        sess["role"] = "Student"
        sess["studentId"] = "202400101"

    student_attempt = client.get("/admin", follow_redirects=False)
    assert student_attempt.status_code in (302, 403)


# 3. /api/gpa/simulate rejects unauthenticated requests (401) and succeeds with student session
def test_gpa_simulator_auth_enforcement(client):
    _clear_session(client)
    payload = {
        "student_id": "202400101",
        "planned_courses": [{"courseCode": "CSAI 203", "credits": 3, "grade": "A"}],
    }
    unauth = client.post("/api/gpa/simulate", json=payload)
    assert unauth.status_code == 401

    with client.session_transaction() as sess:
        sess["user_id"] = "USR-STU-01"
        sess["name"] = "Youssef Ahmed"
        sess["role"] = "Student"
        sess["studentId"] = "202400101"

    auth = client.post("/api/gpa/simulate", json=payload)
    assert auth.status_code == 200
    assert auth.get_json()["termGpa"] == 4.0


# 4. RBAC / Session isolation: Student cannot access Advisor portal
def test_student_blocked_from_advisor_portal(client):
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = "USR-STU-01"
        sess["name"] = "Youssef Ahmed"
        sess["role"] = "Student"
        sess["studentId"] = "202400101"

    res = client.get("/advisor", follow_redirects=False)
    assert res.status_code == 403