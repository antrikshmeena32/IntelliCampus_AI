import sqlite3
from pathlib import Path
import pandas as pd


DB_PATH = Path("intellicampus.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course TEXT UNIQUE NOT NULL,
                attended INTEGER NOT NULL,
                total INTEGER NOT NULL,
                internal_marks REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date_str TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS timetable (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day TEXT NOT NULL,
                slot TEXT NOT NULL,
                course TEXT NOT NULL,
                room TEXT NOT NULL,
                faculty TEXT NOT NULL,
                batch TEXT NOT NULL
            )
            """
        )

        course_count = conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
        if course_count == 0:
            conn.executemany(
                "INSERT INTO courses (course, attended, total, internal_marks) VALUES (?, ?, ?, ?)",
                [
                    ("Machine Learning", 24, 28, 27.0),
                    ("Data Science", 22, 28, 25.0),
                    ("Cloud & Web Tech", 25, 28, 28.0),
                    ("Database Systems", 21, 28, 24.0),
                ],
            )

        notice_count = conn.execute("SELECT COUNT(*) FROM notices").fetchone()[0]
        if notice_count == 0:
            conn.executemany(
                "INSERT INTO notices (date_str, title, category) VALUES (?, ?, ?)",
                [
                    ("03 Dec 2026", "End-Semester Practical Exam Schedule Released", "Exam"),
                    ("28 Nov 2026", "Minimum 75% Attendance Verification Notice", "Academic"),
                    ("25 Nov 2026", "AI & Data Science Project Showcase Registration", "Department"),
                ],
            )

        slot_count = conn.execute("SELECT COUNT(*) FROM timetable").fetchone()[0]
        if slot_count == 0:
            conn.executemany(
                "INSERT INTO timetable (day, slot, course, room, faculty, batch) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    ("Monday", "09:30 - 10:30", "Machine Learning", "Lab-302", "Dr. Sharma", "BCA-AI-A"),
                    ("Tuesday", "10:30 - 11:30", "Data Science", "CR-104", "Prof. Verma", "BCA-AI-A"),
                    ("Wednesday", "11:30 - 12:30", "Cloud & Web Tech", "Lab-305", "Prof. Nair", "BCA-AI-A"),
                ],
            )


def fetch_courses_df() -> pd.DataFrame:
    with get_connection() as conn:
        df = pd.read_sql_query(
            "SELECT course AS Course, attended AS Attended, total AS Total, internal_marks AS 'Internal (30)' FROM courses ORDER BY id ASC",
            conn,
        )
    return df


def save_courses_df(df: pd.DataFrame) -> None:
    if df is None or df.empty:
        return
    clean = df.copy()
    clean["Course"] = clean["Course"].astype(str).str.strip()
    clean = clean[clean["Course"] != ""]
    with get_connection() as conn:
        conn.execute("DELETE FROM courses")
        for _, row in clean.iterrows():
            conn.execute(
                "INSERT INTO courses (course, attended, total, internal_marks) VALUES (?, ?, ?, ?)",
                (
                    row["Course"],
                    int(row.get("Attended", 0)),
                    max(1, int(row.get("Total", 1))),
                    float(row.get("Internal (30)", 0.0)),
                ),
            )


def fetch_notices_df() -> pd.DataFrame:
    with get_connection() as conn:
        return pd.read_sql_query(
            "SELECT date_str AS Date, title AS Title, category AS Category FROM notices ORDER BY id DESC",
            conn,
        )


def add_notice(date_str: str, title: str, category: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO notices (date_str, title, category) VALUES (?, ?, ?)",
            (date_str.strip(), title.strip(), category.strip()),
        )


def fetch_timetable_df() -> pd.DataFrame:
    with get_connection() as conn:
        return pd.read_sql_query(
            "SELECT day AS Day, slot AS Slot, course AS Course, room AS Room, faculty AS Faculty, batch AS Batch FROM timetable ORDER BY id ASC",
            conn,
        )


def add_timetable_slot(day: str, slot: str, course: str, room: str, faculty: str, batch: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO timetable (day, slot, course, room, faculty, batch) VALUES (?, ?, ?, ?, ?, ?)",
            (day.strip(), slot.strip(), course.strip(), room.strip(), faculty.strip(), batch.strip()),
        )