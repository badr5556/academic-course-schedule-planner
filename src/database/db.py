import sqlite3
import os


class DatabaseConnection:
    """Singleton connection manager for the SQLite database."""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseConnection, cls).__new__(cls)
            base_dir = os.path.dirname(os.path.abspath(__file__))
            cls._instance.db_path = os.path.join(base_dir, "academic_planner.db")
        return cls._instance

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn


def get_db_connection():
    """Helper kept so all team modules can keep importing get_db_connection."""
    return DatabaseConnection().get_connection()