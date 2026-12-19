"""
Strategy Pattern implementations for Phase 5 Bonus (1D, FR-27, FR-28).

1. ExceptionValidationStrategy (FR-27):
   Interchangeable validation rules for schedule exception/override requests
   (CreditOverload, PrerequisiteWaiver, ClosedSectionOverride).

2. WorkloadBalancingStrategy (FR-28):
   Interchangeable advisor workload scoring and recommendation rules
   (StudentCount vs Weighted Workload).
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


# =============================================================================
# 1. Strategy Family: Schedule Exception / Override Validation (FR-27)
# =============================================================================

class ExceptionValidationStrategy(ABC):
    """Abstract strategy interface for evaluating student exception requests."""

    name: str = "BaseExceptionStrategy"

    @abstractmethod
    def evaluate(
        self,
        student: Dict[str, Any],
        request_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Return eligibility assessment dict."""
        raise NotImplementedError


class CreditOverloadStrategy(ExceptionValidationStrategy):
    """Validates credit-hour overload requests based on CGPA thresholds."""

    name = "CreditOverloadStrategy"
    STANDARD_LIMIT = 18

    def evaluate(
        self,
        student: Dict[str, Any],
        request_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        cgpa = float(student.get("cgpa", 0.0))
        requested = int(request_data.get("requested_credits") or 0)

        if requested <= self.STANDARD_LIMIT:
            return {
                "eligible": False,
                "auto_recommended": False,
                "strategy": self.name,
                "summary": (
                    f"Requested {requested} credits does not exceed the standard "
                    f"{self.STANDARD_LIMIT}-credit limit."
                ),
            }

        if cgpa >= 3.50 and requested <= 24:
            return {
                "eligible": True,
                "auto_recommended": True,
                "strategy": self.name,
                "summary": (
                    f"Recommended: High-standing student (CGPA {cgpa:.2f}) "
                    f"qualifies for up to 24 credits (requested {requested})."
                ),
            }

        if cgpa >= 3.00 and requested <= 21:
            return {
                "eligible": True,
                "auto_recommended": True,
                "strategy": self.name,
                "summary": (
                    f"Recommended: Good-standing student (CGPA {cgpa:.2f}) "
                    f"qualifies for up to 21 credits (requested {requested})."
                ),
            }

        return {
            "eligible": False,
            "auto_recommended": False,
            "strategy": self.name,
            "summary": (
                f"Requires manual review / likely deny: CGPA {cgpa:.2f} does not "
                f"meet threshold for {requested} credits."
            ),
        }


class PrerequisiteWaiverStrategy(ExceptionValidationStrategy):
    """Validates prerequisite waiver requests using completed courses & CGPA."""

    name = "PrerequisiteWaiverStrategy"

    def evaluate(
        self,
        student: Dict[str, Any],
        request_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        cgpa = float(student.get("cgpa", 0.0))
        completed_credits = int(student.get("completedCredits", 0))
        course_code = (request_data.get("course_code") or "").strip().upper()
        missing_prereqs = request_data.get("missing_prereqs", [])

        if not course_code:
            return {
                "eligible": False,
                "auto_recommended": False,
                "strategy": self.name,
                "summary": "A target course code is required for a prerequisite waiver.",
            }

        if not missing_prereqs:
            return {
                "eligible": True,
                "auto_recommended": True,
                "strategy": self.name,
                "summary": f"All prerequisites for {course_code} are already satisfied.",
            }

        if len(missing_prereqs) == 1 and cgpa >= 2.75 and completed_credits >= 30:
            return {
                "eligible": True,
                "auto_recommended": True,
                "strategy": self.name,
                "summary": (
                    f"Recommended for advisor approval: single missing prerequisite "
                    f"({missing_prereqs[0]}) with CGPA {cgpa:.2f} and "
                    f"{completed_credits} completed credits."
                ),
            }

        return {
            "eligible": False,
            "auto_recommended": False,
            "strategy": self.name,
            "summary": (
                f"High risk: missing {len(missing_prereqs)} prerequisite(s) "
                f"({', '.join(missing_prereqs)}) with CGPA {cgpa:.2f}."
            ),
        }


class ClosedSectionOverrideStrategy(ExceptionValidationStrategy):
    """Validates capacity override requests for full sections (seniority priority)."""

    name = "ClosedSectionOverrideStrategy"

    def evaluate(
        self,
        student: Dict[str, Any],
        request_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        semester = int(student.get("semester", 1))
        completed_credits = int(student.get("completedCredits", 0))
        course_code = (request_data.get("course_code") or "").strip().upper()

        if not course_code:
            return {
                "eligible": False,
                "auto_recommended": False,
                "strategy": self.name,
                "summary": "A target course code is required for a section override.",
            }

        if semester >= 6 or completed_credits >= 90:
            return {
                "eligible": True,
                "auto_recommended": True,
                "strategy": self.name,
                "summary": (
                    f"Recommended: Senior student (Semester {semester}, "
                    f"{completed_credits} credits) prioritized for {course_code} override."
                ),
            }

        return {
            "eligible": False,
            "auto_recommended": False,
            "strategy": self.name,
            "summary": (
                f"Standard priority: Student is in Semester {semester} "
                f"({completed_credits} credits); use waitlist unless justified."
            ),
        }


class ExceptionEvaluator:
    """Context class that delegates validation to the configured Strategy."""

    _STRATEGY_MAP = {
        "CreditOverload": CreditOverloadStrategy,
        "PrerequisiteWaiver": PrerequisiteWaiverStrategy,
        "ClosedSectionOverride": ClosedSectionOverrideStrategy,
    }

    def __init__(self, strategy: Optional[ExceptionValidationStrategy] = None):
        self._strategy = strategy

    def set_strategy(self, strategy: ExceptionValidationStrategy) -> None:
        self._strategy = strategy

    @classmethod
    def for_request_type(cls, request_type: str) -> "ExceptionEvaluator":
        strategy_cls = cls._STRATEGY_MAP.get(request_type)
        if not strategy_cls:
            raise ValueError(f"Unsupported exception request type: {request_type}")
        return cls(strategy_cls())

    def evaluate(
        self,
        student: Dict[str, Any],
        request_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        if self._strategy is None:
            raise ValueError("No validation strategy configured.")
        return self._strategy.evaluate(student, request_data)


# =============================================================================
# 2. Strategy Family: Advisor Workload Calculation & Balancing (FR-28)
# =============================================================================

class WorkloadBalancingStrategy(ABC):
    """Abstract strategy interface for scoring and balancing advisor workload."""

    name: str = "BaseWorkloadStrategy"

    @abstractmethod
    def calculate_score(self, advisor_metrics: Dict[str, Any]) -> float:
        """Compute numeric workload score (lower means lighter load)."""
        raise NotImplementedError


class StudentCountWorkloadStrategy(WorkloadBalancingStrategy):
    """Scores advisors strictly by total number of assigned students."""

    name = "StudentCountWorkloadStrategy"

    def calculate_score(self, advisor_metrics: Dict[str, Any]) -> float:
        return float(advisor_metrics.get("student_count", 0))


class WeightedWorkloadStrategy(WorkloadBalancingStrategy):
    """Scores advisors using students + pending schedules + pending exceptions."""

    name = "WeightedWorkloadStrategy"

    def calculate_score(self, advisor_metrics: Dict[str, Any]) -> float:
        students = float(advisor_metrics.get("student_count", 0))
        pending_schedules = float(advisor_metrics.get("pending_schedules", 0))
        pending_exceptions = float(advisor_metrics.get("pending_exceptions", 0))
        return round(
            students * 1.0 + pending_schedules * 1.5 + pending_exceptions * 2.0,
            2,
        )


class AdvisorWorkloadBalancer:
    """Context class that ranks advisors using an interchangeable Strategy."""

    _STRATEGY_MAP = {
        "count": StudentCountWorkloadStrategy,
        "weighted": WeightedWorkloadStrategy,
    }

    def __init__(self, strategy: Optional[WorkloadBalancingStrategy] = None):
        self._strategy = strategy or WeightedWorkloadStrategy()

    def set_strategy(self, strategy: WorkloadBalancingStrategy) -> None:
        self._strategy = strategy

    @property
    def strategy_name(self) -> str:
        return self._strategy.name

    @classmethod
    def from_key(cls, key: str) -> "AdvisorWorkloadBalancer":
        strategy_cls = cls._STRATEGY_MAP.get((key or "weighted").lower(), WeightedWorkloadStrategy)
        return cls(strategy_cls())

    def rank_advisors(self, advisors: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        ranked = []
        for adv in advisors:
            item = dict(adv)
            item["workload_score"] = self._strategy.calculate_score(item)
            ranked.append(item)
        ranked.sort(key=lambda a: (a["workload_score"], a.get("advisorId", "")))
        return ranked

    def recommend_advisor(
        self,
        advisors: List[Dict[str, Any]],
        exclude_advisor_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        candidates = [
            a for a in advisors if a.get("advisorId") != exclude_advisor_id
        ]
        if not candidates:
            return None
        return self.rank_advisors(candidates)[0]