from src.database.db import get_db_connection


class User:
    def __init__(self, user_id, name, email, password, role, extra_info=None):
        self.user_id = user_id
        self.name = name
        self.email = email
        self.password = password
        self.role = role
        self.extra_info = extra_info or {}

    @staticmethod
    def get_by_email(email):
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT userId, name, email, password, role
                FROM USERS
                WHERE LOWER(email) = LOWER(?)
                """,
                ((email or "").strip(),),
            ).fetchone()
            if not row:
                return None

            extra = {}
            if row["role"] == "Student":
                stu = conn.execute(
                    """
                    SELECT studentId, advisorId, major, semester, gpa, cgpa, completedCredits
                    FROM STUDENTS
                    WHERE userId = ?
                    """,
                    (row["userId"],),
                ).fetchone()
                if stu:
                    extra = dict(stu)
            elif row["role"] == "AcademicAdvisor":
                adv = conn.execute(
                    """
                    SELECT advisorId, department
                    FROM ACADEMIC_ADVISORS
                    WHERE userId = ?
                    """,
                    (row["userId"],),
                ).fetchone()
                if adv:
                    extra = dict(adv)
            elif row["role"] == "SystemAdmin":
                adm = conn.execute(
                    """
                    SELECT adminId
                    FROM SYSTEM_ADMINS
                    WHERE userId = ?
                    """,
                    (row["userId"],),
                ).fetchone()
                if adm:
                    extra = dict(adm)

            return User(
                user_id=row["userId"],
                name=row["name"],
                email=row["email"],
                password=row["password"],
                role=row["role"],
                extra_info=extra,
            )
        finally:
            conn.close()


class Student(User):
    pass


class AcademicAdvisor(User):
    pass


class SystemAdmin(User):
    pass


class CourseSection:
    def __init__(self, section_id, course_code, days, time_slot, room, instructor):
        self.section_id = section_id
        self.course_code = course_code
        self.days = days
        self.time_slot = time_slot
        self.room = room
        self.instructor = instructor


class Course:
    def __init__(self, course_code, course_name, credits, sections=None):
        self.course_code = course_code
        self.course_name = course_name
        self.credits = credits
        self.sections = sections or []

    @staticmethod
    def search(course_code="", course_name="", department="", instructor="", no_thursday=False):
        conn = get_db_connection()
        try:
            query = """
                SELECT
                    c.courseCode,
                    c.courseName,
                    c.credits,
                    s.sectionId,
                    s.days,
                    s.timeSlot,
                    s.room,
                    s.instructor
                FROM COURSES c
                LEFT JOIN COURSE_SECTIONS s ON c.courseCode = s.courseCode
                WHERE 1=1
            """
            params = []

            if course_code and course_code.strip():
                query += " AND LOWER(c.courseCode) LIKE LOWER(?)"
                params.append(f"%{course_code.strip()}%")

            if course_name and course_name.strip():
                query += " AND LOWER(c.courseName) LIKE LOWER(?)"
                params.append(f"%{course_name.strip()}%")

            if department and department.strip():
                query += " AND UPPER(c.courseCode) LIKE UPPER(?)"
                params.append(f"{department.strip()}%")

            if instructor and instructor.strip():
                query += " AND LOWER(COALESCE(s.instructor, '')) LIKE LOWER(?)"
                params.append(f"%{instructor.strip()}%")

            if no_thursday:
                query += " AND LOWER(COALESCE(s.days, '')) NOT LIKE '%thu%'"

            query += " ORDER BY c.courseCode, s.sectionId"
            rows = conn.execute(query, params).fetchall()

            courses_map = {}
            for r in rows:
                code = r["courseCode"]
                if code not in courses_map:
                    courses_map[code] = Course(
                        course_code=code,
                        course_name=r["courseName"],
                        credits=r["credits"],
                        sections=[],
                    )
                if r["sectionId"]:
                    courses_map[code].sections.append(
                        CourseSection(
                            section_id=r["sectionId"],
                            course_code=code,
                            days=r["days"],
                            time_slot=r["timeSlot"],
                            room=r["room"],
                            instructor=r["instructor"],
                        )
                    )

            return list(courses_map.values())
        finally:
            conn.close()