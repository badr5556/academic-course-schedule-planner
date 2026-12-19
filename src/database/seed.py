import sqlite3
import os
import sys

# Ensure project root is on sys.path if seed.py is run directly
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.database.db import DatabaseConnection

# Kept for backwards compatibility if anything imports DB_PATH directly
DB_PATH = os.path.join(BASE_DIR, "academic_planner.db")


def init_db(db_path=None):
    # Use the provided path, or fall back to the active DatabaseConnection path
    target_path = str(db_path) if db_path is not None else DatabaseConnection().db_path
    conn = sqlite3.connect(target_path)
    try:
        # Create tables from schema.sql and populate initial data from seed.sql
        with open(os.path.join(BASE_DIR, "schema.sql"), "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        with open(os.path.join(BASE_DIR, "seed.sql"), "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
    finally:
        conn.close()
    print("Database created and seeded successfully!")


if __name__ == "__main__":
    init_db()