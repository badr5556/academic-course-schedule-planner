# Academic Course & Schedule Planner

A web-based academic planning system built with Python and Flask for Zewail City's CSAI 203 Software Engineering course. It handles course registration, weekly timetable building with conflict validation and waitlists, GPA simulation, degree auditing, advisor review, admin operations, analytics, and a full exception/workflow engine.

## Team

| Member | ID | Track |
| --- | --- | --- |
| Badr Mostafa Ahmed | 202507541 | Track 1: Authentication, Role-Based Access & Course Catalog |
| Ziad Mohamed Ahmed | 202508680 | Track 2: Weekly Timetable Builder, Validation Rules & Waitlist |
| Yousef Mahmoud Essmat | 202506278 | Track 3: GPA Predictor, Degree Audit, Advisor Review & Repo/DB Architecture |

## Features

- **Authentication & RBAC** - login, logout, role-based route protection for Student, Advisor, and Admin, optional admin two-factor code.
- **Course catalog** - browse and search courses, prerequisites, credit hours, and seat availability.
- **Timetable builder** - build a weekly schedule with conflict detection (time overlap, duplicate course, seat limit), plus a waitlist when a section is full.
- **GPA predictor** - simulate semester and cumulative GPA before registering.
- **Degree audit** - check remaining requirements against the student's transcript.
- **Advisor review** - advisors approve or reject student plans with comments.
- **Admin panel** - manage courses, sections, and students; user management for students and advisors (FR-25).
- **Analytics dashboard** - enrollment, seat utilization, and department-level statistics.
- **Exception workflow** - strategy-driven handling of registration exceptions (FR-27).
- **Workload rebalancing** - redistribute advisor workload when it exceeds thresholds (FR-28).
- **Audit log** - every admin action recorded through request hooks (FR-26).
- **Notifications** - in-app notifications generated on relevant academic events (FR-29).

## Architecture

- **MVC with an application factory** (`create_app`) so the app can be built per environment and per test.
- **Singleton** `DatabaseConnection` - one configured SQLite connection target for the whole app.
- **Factory** `UserFactory` - builds Student, Advisor, and Admin objects from role.
- **Repository pattern** - `BaseRepository` plus five concrete repositories (course, student, advisor, user, analytics), keeping SQL out of controllers.
- **Strategy pattern** - pluggable exception-handling and workload-rebalancing strategies.
- **Flask Blueprints** - 11 domain blueprints registered on the app, 56 routes in total.
- **Request hooks** - audit logging and notification dispatch attached once at app creation.

## Tech stack

- Python 3.12, Flask, Jinja2
- SQLite (15 tables, schema and seed in `src/database/`)
- pytest for testing
- Docker for containerized runs
- GitHub Actions for CI

## Project structure

```
.
├── config.py                  # Environment configs (development / testing / production)
├── Dockerfile
├── requirements.txt
├── .env.example
├── docs/                      # SRS, design, phase reports
├── src/
│   ├── app.py                 # Application factory, blueprint registration, hooks
│   ├── controllers/           # 11 blueprints (auth, catalog, schedule, gpa, advisor,
│   │                          #   admin, user_mgmt, analytics, workflow, audit, notifications)
│   ├── models/                # Domain models, UserFactory, strategies, services
│   ├── repositories/          # BaseRepository + concrete repositories
│   ├── database/              # db.py (Singleton), schema.sql, seed.sql, seed.py
│   ├── templates/             # Jinja2 templates
│   ├── static/                # CSS / JS
│   └── tests/                 # Additional phase tests
└── tests/                     # Main test suite
```

## Getting started

1. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Windows: .venv\Scripts\activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Configure the environment. Copy `.env.example` to `.env` and set:

   ```
   FLASK_ENV=development
   SECRET_KEY=your-secret-key
   ADMIN_2FA_CODE=your-6-digit-code
   ```

   In production, `SECRET_KEY` is required - the app refuses to start without it.

4. Run the app:

   ```bash
   python src/app.py
   ```

   The database is created and seeded automatically on first run if it does not exist. The server listens on http://127.0.0.1:5000.

## Running the tests

```bash
python -m pytest -v
```

The suite covers authentication and RBAC, catalog, schedule validation and waitlist, GPA and degree audit, advisor review, admin operations, repositories, analytics, audit logging, notifications, and the bonus workflows - 63 tests, all passing.

## CI and Docker

- GitHub Actions runs the full pytest suite on Python 3.12 for pushes to `main` and pull requests, then builds the Docker image to verify the container.
- Local Docker run:

  ```bash
  docker build -t academic-planner .
  docker run -p 5000:5000 academic-planner
  ```

## Documentation

The `docs/` folder holds the project's written deliverables: SRS, design document, phase reports, and the bonus report.

## Database

SQLite, 15 tables, defined in `src/database/schema.sql` and populated from `src/database/seed.sql`. Use `python -m src.database.seed` to re-initialize.
