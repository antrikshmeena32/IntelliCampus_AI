import hashlib
import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "students.db")


def _hash_pw(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def _migrate_students_table(cursor: sqlite3.Cursor) -> None:
    cursor.execute("PRAGMA table_info(students)")
    existing_cols = {row[1] for row in cursor.fetchall()}
    if "sem1_marks" not in existing_cols:
        cursor.execute("ALTER TABLE students ADD COLUMN sem1_marks REAL NOT NULL DEFAULT 75.0")
        cursor.execute("UPDATE students SET sem1_marks = marks")
    if "sem2_marks" not in existing_cols:
        cursor.execute("ALTER TABLE students ADD COLUMN sem2_marks REAL NOT NULL DEFAULT 78.0")
        cursor.execute("UPDATE students SET sem2_marks = marks")
    if "end_term_marks" not in existing_cols:
        cursor.execute("ALTER TABLE students ADD COLUMN end_term_marks REAL NOT NULL DEFAULT 80.0")
        cursor.execute("UPDATE students SET end_term_marks = marks")
    if "email" not in existing_cols:
        cursor.execute("ALTER TABLE students ADD COLUMN email TEXT NOT NULL DEFAULT ''")


def create_table() -> None:
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_no TEXT NOT NULL,
            department TEXT NOT NULL,
            email TEXT NOT NULL DEFAULT '',
            sem1_marks REAL NOT NULL DEFAULT 75.0,
            sem2_marks REAL NOT NULL DEFAULT 78.0,
            end_term_marks REAL NOT NULL DEFAULT 80.0,
            marks REAL NOT NULL DEFAULT 77.7,
            attendance REAL NOT NULL DEFAULT 80.0,
            study_hours REAL NOT NULL DEFAULT 12.0
        )
        """
    )
    _migrate_students_table(cursor)

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            roll_no TEXT DEFAULT ''
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS notices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            message TEXT NOT NULL,
            posted_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS email_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipient_email TEXT NOT NULL,
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            delivery_mode TEXT NOT NULL,
            sent_by TEXT NOT NULL,
            sent_at TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT NOT NULL,
            day_of_week TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            subject TEXT NOT NULL,
            faculty_name TEXT NOT NULL,
            room_no TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            department TEXT NOT NULL DEFAULT 'BCA (AI & DS)',
            due_date TEXT NOT NULL,
            description TEXT NOT NULL,
            posted_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS assignment_submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assignment_id INTEGER NOT NULL,
            student_username TEXT NOT NULL,
            student_name TEXT NOT NULL,
            roll_no TEXT NOT NULL,
            submission_note TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Submitted',
            submitted_at TEXT NOT NULL,
            UNIQUE(assignment_id, student_username)
        )
        """
    )

    # Seed default users if table is empty
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        default_users = [
            ("System Admin", "admin", _hash_pw("admin123"), "Admin", ""),
            ("Ms. Neha Jain", "faculty", _hash_pw("faculty123"), "Faculty", ""),
            ("Antriksh Meena", "24bcan0260", _hash_pw("student123"), "Student", "24BCAN0260"),
        ]
        cursor.executemany(
            "INSERT INTO users (full_name, username, password, role, roll_no) VALUES (?, ?, ?, ?, ?)",
            default_users,
        )

    # Seed sample student if table is empty
    cursor.execute("SELECT COUNT(*) FROM students")
    if cursor.fetchone()[0] == 0:
        add_student_with_conn(
            cursor,
            name="Antriksh Meena",
            roll_no="24BCAN0260",
            department="BCA (AI & DS)",
            attendance=85.0,
            study_hours=15.0,
            sem1_marks=84.0,
            sem2_marks=86.0,
            end_term_marks=88.0,
            email="antriksh.24bcan0260@jecrcu.edu.in",
        )

    # Seed initial notice if empty
    cursor.execute("SELECT COUNT(*) FROM notices")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO notices (title, category, message, posted_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                "Major Project & End-Semester Portal Active",
                "Academic",
                "Maintain minimum 75% attendance and verify semester marks & submissions on IntelliCampus AI.",
                "Ms. Neha Jain",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )

    # Seed initial timetable slot if empty
    cursor.execute("SELECT COUNT(*) FROM timetable")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO timetable (department, day_of_week, time_slot, subject, faculty_name, room_no, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "BCA (AI & DS)",
                "Monday",
                "10:00 AM - 11:00 AM",
                "Artificial Intelligence & Analytics",
                "Ms. Neha Jain",
                "Lab-204",
                "System Admin",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )

    conn.commit()
    conn.close()


def add_student_with_conn(
    cursor: sqlite3.Cursor,
    name: str,
    roll_no: str,
    department: str,
    attendance: float = 80.0,
    marks: float | None = None,
    study_hours: float = 12.0,
    sem1_marks: float = 75.0,
    sem2_marks: float = 78.0,
    end_term_marks: float = 80.0,
    email: str = "",
) -> None:
    s1 = float(sem1_marks)
    s2 = float(sem2_marks)
    et = float(end_term_marks)
    overall = round((s1 + s2 + et) / 3.0, 2) if marks is None else round(float(marks), 2)
    cursor.execute(
        """
        INSERT INTO students (
            name, roll_no, department, email,
            sem1_marks, sem2_marks, end_term_marks,
            marks, attendance, study_hours
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(name).strip(),
            str(roll_no).strip(),
            str(department).strip(),
            str(email).strip(),
            s1,
            s2,
            et,
            overall,
            float(attendance),
            float(study_hours),
        ),
    )


def add_student(
    name: str,
    roll_no: str,
    department: str,
    attendance: float = 80.0,
    marks: float | None = None,
    study_hours: float = 12.0,
    sem1_marks: float = 75.0,
    sem2_marks: float = 78.0,
    end_term_marks: float = 80.0,
    email: str = "",
) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    add_student_with_conn(
        cursor, name, roll_no, department, attendance, marks, study_hours, sem1_marks, sem2_marks, end_term_marks, email
    )
    conn.commit()
    conn.close()


def get_students() -> list[tuple]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, name, roll_no, department, email,
               sem1_marks, sem2_marks, end_term_marks,
               marks, attendance, study_hours
        FROM students
        ORDER BY id DESC
        """
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_student_by_roll(roll_no: str) -> tuple | None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, name, roll_no, department, email,
               sem1_marks, sem2_marks, end_term_marks,
               marks, attendance, study_hours
        FROM students
        WHERE LOWER(roll_no) = LOWER(?)
        ORDER BY id DESC LIMIT 1
        """,
        (str(roll_no).strip(),),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def update_student_marks(
    student_id: int,
    sem1_marks: float,
    sem2_marks: float,
    end_term_marks: float,
    attendance: float,
    study_hours: float,
    email: str | None = None,
) -> None:
    create_table()
    s1 = float(sem1_marks)
    s2 = float(sem2_marks)
    et = float(end_term_marks)
    overall = round((s1 + s2 + et) / 3.0, 2)
    conn = _get_conn()
    cursor = conn.cursor()
    if email is None:
        cursor.execute(
            """
            UPDATE students
            SET sem1_marks = ?, sem2_marks = ?, end_term_marks = ?,
                marks = ?, attendance = ?, study_hours = ?
            WHERE id = ?
            """,
            (s1, s2, et, overall, float(attendance), float(study_hours), int(student_id)),
        )
    else:
        cursor.execute(
            """
            UPDATE students
            SET email = ?, sem1_marks = ?, sem2_marks = ?, end_term_marks = ?,
                marks = ?, attendance = ?, study_hours = ?
            WHERE id = ?
            """,
            (str(email).strip(), s1, s2, et, overall, float(attendance), float(study_hours), int(student_id)),
        )
    conn.commit()
    conn.close()


def delete_student(student_id: int) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM students WHERE id = ?", (int(student_id),))
    conn.commit()
    conn.close()


def verify_user(username: str, password_hash: str) -> dict | None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, full_name, username, role, roll_no FROM users WHERE LOWER(username) = LOWER(?) AND password = ?",
        (str(username).strip(), str(password_hash).strip()),
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row[0],
        "full_name": row[1],
        "username": row[2],
        "role": row[3],
        "roll_no": row[4] or "",
    }


def register_user(full_name: str, username: str, password_hash: str, role: str, roll_no: str = "") -> tuple[bool, str]:
    create_table()
    clean_user = str(username).strip()
    clean_roll = str(roll_no).strip().upper()
    if role == "Student" and not clean_roll:
        return False, "Roll Number is mandatory for Student registration."
    conn = _get_conn()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (full_name, username, password, role, roll_no) VALUES (?, ?, ?, ?, ?)",
            (str(full_name).strip(), clean_user, str(password_hash).strip(), str(role).strip(), clean_roll),
        )
        conn.commit()
        return True, "Account created successfully."
    except sqlite3.IntegrityError:
        return False, "Username already exists."
    finally:
        conn.close()


def update_user_password(user_id: int, current_hash: str, new_hash: str) -> tuple[bool, str]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT password FROM users WHERE id = ?", (int(user_id),))
    row = cursor.fetchone()
    if not row or row[0] != current_hash:
        conn.close()
        return False, "Current password is incorrect."
    cursor.execute("UPDATE users SET password = ? WHERE id = ?", (new_hash, int(user_id)))
    conn.commit()
    conn.close()
    return True, "Password updated successfully."


def get_all_users() -> list[tuple]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id, full_name, username, role, roll_no FROM users ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return rows


def update_user_role(user_id: int, new_role: str) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET role = ? WHERE id = ?", (str(new_role).strip(), int(user_id)))
    conn.commit()
    conn.close()


def delete_user(user_id: int) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id = ?", (int(user_id),))
    conn.commit()
    conn.close()


def add_notice(title: str, category: str, message: str, posted_by: str) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO notices (title, category, message, posted_by, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            str(title).strip(),
            str(category).strip(),
            str(message).strip(),
            str(posted_by).strip(),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()


def get_notices() -> list[tuple]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, category, message, posted_by, created_at FROM notices ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return rows


def delete_notice(notice_id: int) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM notices WHERE id = ?", (int(notice_id),))
    conn.commit()
    conn.close()


def add_timetable_slot(
    department: str,
    day_of_week: str,
    time_slot: str,
    subject: str,
    faculty_name: str,
    room_no: str,
    created_by: str,
) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO timetable (department, day_of_week, time_slot, subject, faculty_name, room_no, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(department).strip(),
            str(day_of_week).strip(),
            str(time_slot).strip(),
            str(subject).strip(),
            str(faculty_name).strip(),
            str(room_no).strip(),
            str(created_by).strip(),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()


def get_timetable_slots(department: str | None = None, day_of_week: str | None = None) -> list[tuple]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    query = "SELECT id, department, day_of_week, time_slot, subject, faculty_name, room_no, created_by, created_at FROM timetable WHERE 1=1"
    params: list = []
    if department and department != "All":
        query += " AND LOWER(department) = LOWER(?)"
        params.append(department.strip())
    if day_of_week and day_of_week != "All":
        query += " AND LOWER(day_of_week) = LOWER(?)"
        params.append(day_of_week.strip())
    query += " ORDER BY id DESC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


def delete_timetable_slot(slot_id: int) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM timetable WHERE id = ?", (int(slot_id),))
    conn.commit()
    conn.close()


def add_assignment(
    title: str,
    subject: str,
    department: str,
    due_date: str,
    description: str,
    posted_by: str,
) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO assignments (title, subject, department, due_date, description, posted_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(title).strip(),
            str(subject).strip(),
            str(department).strip(),
            str(due_date).strip(),
            str(description).strip(),
            str(posted_by).strip(),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()


def get_assignments() -> list[tuple]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, title, subject, department, due_date, description, posted_by, created_at FROM assignments ORDER BY id DESC"
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


def delete_assignment(assignment_id: int) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM assignment_submissions WHERE assignment_id = ?", (int(assignment_id),))
    cursor.execute("DELETE FROM assignments WHERE id = ?", (int(assignment_id),))
    conn.commit()
    conn.close()


def upsert_assignment_submission(
    assignment_id: int,
    student_username: str,
    student_name: str,
    roll_no: str,
    submission_note: str,
    status: str = "Submitted",
) -> None:
    create_table()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO assignment_submissions (
            assignment_id, student_username, student_name, roll_no,
            submission_note, status, submitted_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(assignment_id, student_username) DO UPDATE SET
            student_name = excluded.student_name,
            roll_no = excluded.roll_no,
            submission_note = excluded.submission_note,
            status = excluded.status,
            submitted_at = excluded.submitted_at
        """,
        (
            int(assignment_id),
            str(student_username).strip(),
            str(student_name).strip(),
            str(roll_no).strip(),
            str(submission_note).strip(),
            str(status).strip(),
            now_str,
        ),
    )
    conn.commit()
    conn.close()


def get_assignment_submissions(assignment_id: int | None = None) -> list[tuple]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    if assignment_id is not None:
        cursor.execute(
            """
            SELECT id, assignment_id, student_username, student_name, roll_no, submission_note, status, submitted_at
            FROM assignment_submissions WHERE assignment_id = ? ORDER BY id DESC
            """,
            (int(assignment_id),),
        )
    else:
        cursor.execute(
            """
            SELECT id, assignment_id, student_username, student_name, roll_no, submission_note, status, submitted_at
            FROM assignment_submissions ORDER BY id DESC
            """
        )
    rows = cursor.fetchall()
    conn.close()
    return rows


def log_email(
    recipient_email: str,
    subject: str,
    body: str,
    delivery_mode: str,
    sent_by: str,
) -> None:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO email_logs (recipient_email, subject, body, delivery_mode, sent_by, sent_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            str(recipient_email).strip(),
            str(subject).strip(),
            str(body).strip(),
            str(delivery_mode).strip(),
            str(sent_by).strip(),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()


def get_email_logs() -> list[tuple]:
    create_table()
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, recipient_email, subject, body, delivery_mode, sent_by, sent_at FROM email_logs ORDER BY id DESC"
    )
    rows = cursor.fetchall()
    conn.close()
    return rows