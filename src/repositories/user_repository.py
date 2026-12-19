import sqlite3
from src.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository):
    """Data access layer for admin CRUD management of Students and Academic Advisors."""

    # ---------------- Student Read Queries ----------------

    def list_students(self):
        # Fetch all students with their user account info and assigned advisor details
        return self.fetch_all(
            """
            SELECT s.studentId, s.userId, s.advisorId, s.major, s.semester,
                   s.gpa, s.cgpa, s.completedCredits,
                   u.name, u.email,
                   a.userId AS advisorUserId,
                   au.name AS advisorName
            FROM STUDENTS s
            JOIN USERS u ON s.userId = u.userId
            LEFT JOIN ACADEMIC_ADVISORS a ON s.advisorId = a.advisorId
            LEFT JOIN USERS au ON a.userId = au.userId
            ORDER BY s.studentId
            """
        )

    def get_student(self, student_id):
        # Fetch one student record (with user and advisor info) by studentId
        return self.fetch_one(
            """
            SELECT s.studentId, s.userId, s.advisorId, s.major, s.semester,
                   s.gpa, s.cgpa, s.completedCredits,
                   u.name, u.email,
                   a.userId AS advisorUserId,
                   au.name AS advisorName
            FROM STUDENTS s
            JOIN USERS u ON s.userId = u.userId
            LEFT JOIN ACADEMIC_ADVISORS a ON s.advisorId = a.advisorId
            LEFT JOIN USERS au ON a.userId = au.userId
            WHERE s.studentId = ?
            """,
            (student_id,),
        )

    # ---------------- Advisor Read Queries ----------------

    def list_advisors(self):
        # Fetch all advisors with their user info and total number of assigned students
        return self.fetch_all(
            """
            SELECT a.advisorId, a.userId, a.department, u.name, u.email,
                   COUNT(s.studentId) AS student_count
            FROM ACADEMIC_ADVISORS a
            JOIN USERS u ON a.userId = u.userId
            LEFT JOIN STUDENTS s ON a.advisorId = s.advisorId
            GROUP BY a.advisorId, a.userId, a.department, u.name, u.email
            ORDER BY a.advisorId
            """
        )

    def get_advisor(self, advisor_id):
        # Fetch one advisor record joined with basic user details
        return self.fetch_one(
            """
            SELECT a.advisorId, a.userId, a.department, u.name, u.email
            FROM ACADEMIC_ADVISORS a
            JOIN USERS u ON a.userId = u.userId
            WHERE a.advisorId = ?
            """,
            (advisor_id,),
        )

    # ---------------- Uniqueness Checks ----------------

    def email_exists(self, email, exclude_user_id=None):
        # Check if an email is already taken (case-insensitive); optionally ignore one user during edit
        if exclude_user_id:
            row = self.fetch_one(
                "SELECT 1 FROM USERS WHERE LOWER(email) = LOWER(?) AND userId != ?",
                (email, exclude_user_id),
            )
        else:
            row = self.fetch_one(
                "SELECT 1 FROM USERS WHERE LOWER(email) = LOWER(?)",
                (email,),
            )
        return row is not None

    def student_id_exists(self, student_id):
        # Return True if a student with this ID already exists
        return self.fetch_one(
            "SELECT 1 FROM STUDENTS WHERE studentId = ?", (student_id,)
        ) is not None

    def advisor_id_exists(self, advisor_id):
        # Return True if an advisor with this ID already exists
        return self.fetch_one(
            "SELECT 1 FROM ACADEMIC_ADVISORS WHERE advisorId = ?", (advisor_id,)
        ) is not None

    # ---------------- Student Write Operations (Atomic Transactions) ----------------

    def create_student(
        self,
        user_id,
        student_id,
        name,
        email,
        password,
        advisor_id,
        major,
        semester,
        gpa,
        cgpa,
        completed_credits,
    ):
        # Insert into USERS and STUDENTS in a single transaction so no orphan user is left on failure
        conn = self._get_connection()
        try:
            conn.execute(
                """
                INSERT INTO USERS (userId, name, email, password, role)
                VALUES (?, ?, ?, ?, 'Student')
                """,
                (user_id, name, email, password),
            )
            conn.execute(
                """
                INSERT INTO STUDENTS (
                    studentId, userId, advisorId, major, semester, gpa, cgpa, completedCredits
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (student_id, user_id, advisor_id, major, semester, gpa, cgpa, completed_credits),
            )
            conn.commit()
        except sqlite3.Error:
            # Undo both inserts if anything goes wrong
            conn.rollback()
            raise
        finally:
            conn.close()

    def update_student(
        self,
        student_id,
        user_id,
        name,
        email,
        advisor_id,
        major,
        semester,
        gpa,
        cgpa,
        completed_credits,
        password=None,
    ):
        # Update user account and student academic profile together in one transaction
        conn = self._get_connection()
        try:
            # Only overwrite password if a new password was explicitly provided
            if password:
                conn.execute(
                    "UPDATE USERS SET name = ?, email = ?, password = ? WHERE userId = ? AND role = 'Student'",
                    (name, email, password, user_id),
                )
            else:
                conn.execute(
                    "UPDATE USERS SET name = ?, email = ? WHERE userId = ? AND role = 'Student'",
                    (name, email, user_id),
                )
            conn.execute(
                """
                UPDATE STUDENTS
                SET advisorId = ?, major = ?, semester = ?, gpa = ?, cgpa = ?, completedCredits = ?
                WHERE studentId = ?
                """,
                (advisor_id, major, semester, gpa, cgpa, completed_credits, student_id),
            )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def delete_student(self, student_id):
        # Delete the parent USERS row; ON DELETE CASCADE removes the STUDENTS row and dependent data
        conn = self._get_connection()
        try:
            row = conn.execute(
                """
                SELECT u.userId
                FROM STUDENTS s
                JOIN USERS u ON s.userId = u.userId
                WHERE s.studentId = ? AND u.role = 'Student'
                """,
                (student_id,),
            ).fetchone()
            if not row:
                return 0
            cursor = conn.execute(
                "DELETE FROM USERS WHERE userId = ? AND role = 'Student'",
                (row["userId"],),
            )
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ---------------- Advisor Write Operations (Atomic Transactions) ----------------

    def create_advisor(self, user_id, advisor_id, name, email, password, department):
        # Insert into USERS and ACADEMIC_ADVISORS together so both rows stay in sync
        conn = self._get_connection()
        try:
            conn.execute(
                """
                INSERT INTO USERS (userId, name, email, password, role)
                VALUES (?, ?, ?, ?, 'AcademicAdvisor')
                """,
                (user_id, name, email, password),
            )
            conn.execute(
                """
                INSERT INTO ACADEMIC_ADVISORS (advisorId, userId, department)
                VALUES (?, ?, ?)
                """,
                (advisor_id, user_id, department),
            )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def update_advisor(self, advisor_id, user_id, name, email, department, password=None):
        # Update advisor's user details and department together in one transaction
        conn = self._get_connection()
        try:
            # Keep existing password when password field is left blank
            if password:
                conn.execute(
                    "UPDATE USERS SET name = ?, email = ?, password = ? WHERE userId = ? AND role = 'AcademicAdvisor'",
                    (name, email, password, user_id),
                )
            else:
                conn.execute(
                    "UPDATE USERS SET name = ?, email = ? WHERE userId = ? AND role = 'AcademicAdvisor'",
                    (name, email, user_id),
                )
            conn.execute(
                "UPDATE ACADEMIC_ADVISORS SET department = ? WHERE advisorId = ?",
                (department, advisor_id),
            )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ---------------- Advisor Delete Guards ----------------

    def count_advisor_students(self, advisor_id):
        # Count students currently assigned to this advisor (blocks deletion due to ON DELETE RESTRICT)
        row = self.fetch_one(
            "SELECT COUNT(*) AS cnt FROM STUDENTS WHERE advisorId = ?",
            (advisor_id,),
        )
        return int(row["cnt"]) if row else 0

    def count_advisor_reassignment_refs(self, advisor_id, user_id):
        # Check if this advisor appears in historical reassignment logs (blocks FK violation on delete)
        row = self.fetch_one(
            """
            SELECT COUNT(*) AS cnt
            FROM ADVISOR_REASSIGNMENT_LOG
            WHERE oldAdvisorId = ? OR newAdvisorId = ? OR reassignedBy = ?
            """,
            (advisor_id, advisor_id, user_id),
        )
        return int(row["cnt"]) if row else 0

    def delete_advisor(self, advisor_id):
        # Delete the advisor's USERS row; ON DELETE CASCADE removes the ACADEMIC_ADVISORS row
        conn = self._get_connection()
        try:
            row = conn.execute(
                """
                SELECT u.userId
                FROM ACADEMIC_ADVISORS a
                JOIN USERS u ON a.userId = u.userId
                WHERE a.advisorId = ? AND u.role = 'AcademicAdvisor'
                """,
                (advisor_id,),
            ).fetchone()
            if not row:
                return 0
            cursor = conn.execute(
                "DELETE FROM USERS WHERE userId = ? AND role = 'AcademicAdvisor'",
                (row["userId"],),
            )
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()