from src.repositories.base_repository import BaseRepository
from src.repositories.course_repository import CourseRepository
from src.repositories.student_repository import StudentRepository
from src.repositories.advisor_repository import AdvisorRepository
from src.repositories.analytics_repository import AnalyticsRepository

__all__ = [
    "BaseRepository",
    "CourseRepository",
    "StudentRepository",
    "AdvisorRepository",
    "AnalyticsRepository",
]