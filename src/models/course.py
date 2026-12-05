class Course:
    def __init__(
        self,
        courseCode: str,
        courseName: str,
        credits: int,
        prerequisites: list = None,
        corequisites: list = None,
    ):
        self.courseCode = courseCode
        self.courseName = courseName
        self.credits = credits
        self.prerequisites = prerequisites or []
        self.corequisites = corequisites or []

    def to_dict(self) -> dict:
        return {
            "courseCode": self.courseCode,
            "courseName": self.courseName,
            "credits": self.credits,
            "prerequisites": self.prerequisites,
            "corequisites": self.corequisites,
        }


class CourseSection:
    def __init__(
        self,
        sectionId: str,
        courseCode: str,
        days: str,
        timeSlot: str,
        room: str,
        instructor: str,
        capacity: int,
        enrolledCount: int = 0,
    ):
        self.sectionId = sectionId
        self.courseCode = courseCode
        self.days = days
        self.timeSlot = timeSlot
        self.room = room
        self.instructor = instructor
        self.capacity = capacity
        self.enrolledCount = enrolledCount

    def is_full(self) -> bool:
        return self.enrolledCount >= self.capacity

    def available_seats(self) -> int:
        return max(0, self.capacity - self.enrolledCount)

    def to_dict(self) -> dict:
        return {
            "sectionId": self.sectionId,
            "courseCode": self.courseCode,
            "days": self.days,
            "timeSlot": self.timeSlot,
            "room": self.room,
            "instructor": self.instructor,
            "capacity": self.capacity,
            "enrolledCount": self.enrolledCount,
            "isFull": self.is_full(),
        }