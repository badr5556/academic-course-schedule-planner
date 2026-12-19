"""
Flask Blueprint for Course Catalog & Search routes (Bonus 1A).
"""

from flask import Blueprint, render_template, request, session
from src.controllers.track1_controller import CatalogController

catalog_bp = Blueprint("catalog", __name__)


@catalog_bp.route("/catalog")
def catalog():
    filters = {
        "course_code": request.args.get("course_code", ""),
        "course_name": request.args.get("course_name", ""),
        "department": request.args.get("department", ""),
        "instructor": request.args.get("instructor", ""),
        "no_thursday": request.args.get("no_thursday") == "1",
    }
    courses = CatalogController.search_courses(filters)
    return render_template(
        "catalog.html",
        courses=courses,
        filters=filters,
        user_name=session.get("name"),
        role=session.get("role"),
    )