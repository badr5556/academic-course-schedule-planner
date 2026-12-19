from src.repositories.base_repository import BaseRepository


class CourseRepository(BaseRepository):
    """Data access layer for courses and course sections."""

    def get_all_courses(self):
        # Return all courses ordered by course code
        return self.fetch_all(
            "SELECT courseCode, courseName, credits FROM COURSES ORDER BY courseCode"
        )

    def course_exists(self, course_code):
        # Check whether a course code already exists in COURSES
        row = self.fetch_one(
            "SELECT 1 FROM COURSES WHERE courseCode = ?",
            (course_code,),
        )
        return row is not None

    def add_course(self, course_code, course_name, credits):
        # Insert a new course into the catalog
        return self.execute(
            "INSERT INTO COURSES (courseCode, courseName, credits) VALUES (?, ?, ?)",
            (course_code, course_name, credits),
        )

    def is_course_in_academic_records(self, course_code):
        # Check if any student academic record references this course
        row = self.fetch_one(
            "SELECT 1 FROM ACADEMIC_RECORDS WHERE courseCode = ? LIMIT 1",
            (course_code,),
        )
        return row is not None

    def delete_course(self, course_code):
        # Delete a course by its code and return the number of deleted rows
        return self.execute(
            "DELETE FROM COURSES WHERE courseCode = ?",
            (course_code,),
        )

    def get_all_sections(self):
        # Return all course sections ordered by course code and section ID
        return self.fetch_all(
            """
            SELECT sectionId, courseCode, days, timeSlot, room, instructor, capacity, enrolledCount
            FROM COURSE_SECTIONS
            ORDER BY courseCode, sectionId
            """
        )

    def get_sections_for_conflict_check(self):
        # Fetch minimal section scheduling fields needed to detect room/instructor clashes
        return self.fetch_all(
            "SELECT sectionId, courseCode, days, timeSlot, room, instructor FROM COURSE_SECTIONS"
        )

    def section_exists(self, section_id):
        # Check whether a section ID already exists
        row = self.fetch_one(
            "SELECT 1 FROM COURSE_SECTIONS WHERE sectionId = ?",
            (section_id,),
        )
        return row is not None

    def add_section(self, section_id, course_code, days, time_slot, room, instructor, capacity):
        # Insert a new course section with an initial enrolled count of 0
        return self.execute(
            """
            INSERT INTO COURSE_SECTIONS
                (sectionId, courseCode, days, timeSlot, room, instructor, capacity, enrolledCount)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (section_id, course_code, days, time_slot, room, instructor, capacity),
        )

    def delete_section(self, section_id):
        # Delete a section by its ID and return the number of deleted rows
        return self.execute(
            "DELETE FROM COURSE_SECTIONS WHERE sectionId = ?",
            (section_id,),
        )