import os
import sys
from flask import Flask, render_template, request, redirect, url_for, session

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.controllers.track1_controller import AuthController, CatalogController

app = Flask(__name__, template_folder="templates")
app.secret_key = os.environ.get("SECRET_KEY", "csai203-phase4-track1-key")


@app.route("/")
def index():
    if session.get("user_id"):
        return AuthController.redirect_by_role()
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        two_fa_code = request.form.get("two_fa_code", "")
        ok, message = AuthController.authenticate(email, password, two_fa_code)
        if ok:
            return AuthController.redirect_by_role()
        error = message

    return render_template("login.html", error=error, email=email)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/catalog")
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


@app.route("/advisor")
def advisor_home():
    return f"AcademicAdvisor Portal — {session.get('name', 'Guest')} | <a href='/catalog'>Catalog</a> | <a href='/logout'>Logout</a>"


@app.route("/admin")
def admin_home():
    return f"SystemAdmin Portal — {session.get('name', 'Guest')} | <a href='/catalog'>Catalog</a> | <a href='/logout'>Logout</a>"


if __name__ == "__main__":
    app.run(debug=True)