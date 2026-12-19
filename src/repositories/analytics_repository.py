from src.repositories.base_repository import BaseRepository


class AnalyticsRepository(BaseRepository):
    """Data access layer for admin analytics queries."""

    def get_courses_count(self):
        # Count total courses in the catalog
        return self.fetch_one("SELECT COUNT(*) AS cnt FROM COURSES")["cnt"]

    def get_sections_stats(self):
        # Return total section count, total capacity, and total enrolled students
        return self.fetch_one(
            """
            SELECT COUNT(*) AS cnt,
                   COALESCE(SUM(capacity), 0) AS total_cap,
                   COALESCE(SUM(enrolledCount), 0) AS total_enrolled
            FROM COURSE_SECTIONS
            """
        )

    def get_students_stats(self):
        # Return total student count and average CGPA
        return self.fetch_one(
            """
            SELECT COUNT(*) AS cnt,
                   AVG(cgpa) AS avg_cgpa
            FROM STUDENTS
            """
        )

    def get_active_waitlist_count(self):
        # Count waitlist entries currently in 'Waiting' status
        return self.fetch_one(
            "SELECT COUNT(*) AS cnt FROM WAITLIST_ENTRIES WHERE status = 'Waiting'"
        )["cnt"]

    def get_schedule_status_counts(self):
        # Group schedules by status and count each group
        return self.fetch_all(
            """
            SELECT status, COUNT(*) AS count
            FROM SCHEDULES
            GROUP BY status
            ORDER BY count DESC, status ASC
            """
        )

    def get_top_courses(self, limit=10):
        # Return the top enrolled courses with section counts and capacities
        return self.fetch_all(
            """
            SELECT c.courseCode,
                   c.courseName,
                   COUNT(s.sectionId) AS sections_count,
                   COALESCE(SUM(s.enrolledCount), 0) AS total_enrolled,
                   COALESCE(SUM(s.capacity), 0) AS total_capacity
            FROM COURSES c
            LEFT JOIN COURSE_SECTIONS s ON s.courseCode = c.courseCode
            GROUP BY c.courseCode, c.courseName
            ORDER BY total_enrolled DESC, c.courseCode ASC
            LIMIT ?
            """,
            (limit,),
        )

    def get_waitlist_hotspots(self, limit=10):
        # Return sections with the highest number of waiting students
        return self.fetch_all(
            """
            SELECT w.sectionId,
                   s.courseCode,
                   s.instructor,
                   s.enrolledCount,
                   s.capacity,
                   COUNT(w.entryId) AS waiting_count
            FROM WAITLIST_ENTRIES w
            JOIN COURSE_SECTIONS s ON s.sectionId = w.sectionId
            WHERE w.status = 'Waiting'
            GROUP BY w.sectionId, s.courseCode, s.instructor, s.enrolledCount, s.capacity
            ORDER BY waiting_count DESC, w.sectionId ASC
            LIMIT ?
            """,
            (limit,),
        )

    def get_students_by_major(self):
        # Group students by major with headcount and rounded average CGPA
        return self.fetch_all(
            """
            SELECT major,
                   COUNT(*) AS students_count,
                   ROUND(AVG(cgpa), 2) AS avg_cgpa
            FROM STUDENTS
            GROUP BY major
            ORDER BY students_count DESC, major ASC
            """
        )

    def get_near_full_sections(self, threshold=0.8):
        # Return sections whose occupancy rate is at or above the given threshold (default 80%)
        return self.fetch_all(
            """
            SELECT sectionId, courseCode, instructor, room, days, timeSlot, enrolledCount, capacity
            FROM COURSE_SECTIONS
            WHERE capacity > 0 AND (CAST(enrolledCount AS FLOAT) / capacity) >= ?
            ORDER BY (CAST(enrolledCount AS FLOAT) / capacity) DESC, sectionId ASC
            """,
            (threshold,),
        )