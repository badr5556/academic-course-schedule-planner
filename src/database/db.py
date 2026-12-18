import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "academic_planner.db")


class DatabaseConnection:
    """Singleton connection manager for the SQLite database."""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseConnection, cls).__new__(cls)
        return cls._instance

    @property
    def db_path(self):
        return DB_PATH

    @db_path.setter
    def db_path(self, value):
        global DB_PATH
        DB_PATH = value

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn


def get_db_connection():
    """Helper kept so all team modules can keep importing get_db_connection."""
    return DatabaseConnection().get_connection()