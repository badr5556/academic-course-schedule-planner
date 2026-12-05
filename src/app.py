import os
import sys
from flask import Flask, redirect, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from database.db import DB_PATH
from database.seed import init_db
from controllers.schedule_controller import schedule_bp

app = Flask(__name__)
app.secret_key = "csai203_academic_planner_secret"
app.register_blueprint(schedule_bp)


@app.route("/")
def index():
    return redirect(url_for("schedule.timetable_builder"))


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        init_db()
    app.run(debug=True)