# Academic Course & Schedule Planner

## Project Overview
The **Academic Course & Schedule Planner** is a web-based MVC application built with Python (Flask) and SQLite to streamline semester planning, course registration, GPA simulation, degree auditing, and academic advising.

## Project Team
- **Badr Mostafa Ahmed** (202507541) — Track 1: Authentication, Role Access & Course Catalog
- **Ziad Mohamed Ahmed** (202508680) — Track 2: Weekly Timetable Builder, Validation Rules & Waitlist
- **Yousef Mahmoud Essmat** (202506278) — Track 3: GPA Predictor, Degree Audit, Advisor Review & Repo/DB Architecture

## Tech Stack & Architecture
- **Architecture:** Model-View-Controller (MVC) + Singleton (`DatabaseConnection`) + Factory (`UserFactory`)
- **Backend:** Python 3, Flask (Blueprints), Jinja2
- **Database:** SQLite (`src/database/schema.sql` & `src/database/seed.sql`)
- **Testing:** `pytest` (`tests/test_track3.py`)

## Setup & Run Instructions
1. Install dependencies:
   ```bash
   pip install -r requirements.txt