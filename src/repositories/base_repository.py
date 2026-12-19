from src.database.db import get_db_connection


class BaseRepository:
    """Base repository that centralizes SQLite query execution and cleanup."""

    def _get_connection(self):
        # Open a database connection via the project's Singleton helper
        return get_db_connection()

    def fetch_one(self, query, params=()):
        # Run a SELECT query and return a single row (or None)
        conn = self._get_connection()
        try:
            return conn.execute(query, params).fetchone()
        finally:
            conn.close()

    def fetch_all(self, query, params=()):
        # Run a SELECT query and return all matching rows
        conn = self._get_connection()
        try:
            return conn.execute(query, params).fetchall()
        finally:
            conn.close()

    def execute(self, query, params=()):
        # Run an INSERT, UPDATE, or DELETE query, commit, and return affected row count
        conn = self._get_connection()
        try:
            cursor = conn.execute(query, params)
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()