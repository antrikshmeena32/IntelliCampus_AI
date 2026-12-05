import base64
import csv
import hashlib
import io
import math
import os
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from database import (
    add_assignment,
    add_notice,
    add_student,
    add_timetable_slot,
    create_table,
    delete_assignment,
    delete_notice,
    delete_student,
    delete_timetable_slot,
    delete_user,
    get_all_users,
    get_assignment_submissions,
    get_assignments,
    get_email_logs,
    get_notices,
    get_student_by_roll,
    get_students,
    get_timetable_slots,
    log_email,
    register_user,
    update_student_marks,
    update_user_password,
    update_user_role,
    upsert_assignment_submission,
    verify_user,
)

JECRC_CREST_URL = "https://share.google/yRbMUe9r5ofeGIyqM"
JECRC_CAMPUS_IMAGE_URL = (
    "https://lh3.googleusercontent.com/gps-cs-s/ANWiy9St2dE83jkzRz0u4DYJLq31LARJMb-8u1l8pVExgLPkY-ABLeQQ0qAZQenIh_8YIjQ79PCFizKKR-eW88GzIvkUeoVNVOo68plq-DADkPDfm3c-9ZPKFDz5_ZhJm3YtxY-WgG3GMQ=s1360-w1360-h1020-rw"
)
CAMPUS_ADDRESS = (
    "Plot No. IS-2036 to IS-2039, Ramchandrapura Industrial Area, "
    "Vidhani, Sitapura Extension, Jaipur–303905 Rajasthan, India"
)
CAMPUS_CONTACT = (
    "JECRC University, Jaipur • Department of Computer Applications • "
    "+91-141-2770232 • info@jecrcu.edu.in"
)


st.set_page_config(
    page_title="IntelliCampus AI | JECRC University",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def load_css(path_str: str = "style.css") -> None:
    css_file = Path(path_str)
    if css_file.exists():
        st.markdown(f"<style>{css_file.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _img_src_or_url(local_path: str, fallback_url: str) -> str:
    p = Path(local_path)
    if p.exists() and p.is_file():
        ext = p.suffix.lower().lstrip(".") or "png"
        if ext == "jpg":
            ext = "jpeg"
        b64 = base64.b64encode(p.read_bytes()).decode("utf-8")
        return f"data:image/{ext};base64,{b64}"
    return fallback_url


def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def predict_performance_fallback(att: float, marks: float, hours: float) -> float:
    return round(
        (float(att) * 0.40)
        + (float(marks) * 0.45)
        + (min(float(hours) * 2.5, 100.0) * 0.15),
        1,
    )


def compute_attendance_metrics(attended_classes: int, total_classes: int, target_pct: float) -> tuple[float, str, int]:
    if total_classes <= 0:
        return 0.0, "NO_CLASSES", 0
    pct = (attended_classes / total_classes) * 100.0
    target_ratio = target_pct / 100.0
    if pct >= target_pct:
        if target_ratio > 0:
            safe_bunk = int(math.floor((attended_classes - target_ratio * total_classes) / target_ratio))
        else:
            safe_bunk = total_classes
        return round(pct, 2), "TARGET_ACHIEVED", max(0, safe_bunk)
    if target_ratio < 1.0:
        need = int(math.ceil((target_ratio * total_classes - attended_classes) / (1.0 - target_ratio)))
    else:
        need = 0
    return round(pct, 2), "SHORTFALL", max(0, need)


def send_marks_email(recipient_email: str, subject: str, body: str) -> tuple[bool, str]:
    smtp_host = os.getenv("SMTP_HOST", "")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "")
    sender_email = os.getenv("SMTP_FROM", smtp_user or "noreply@jecrcu.edu.in")

    if smtp_host and smtp_user and smtp_pass:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = sender_email
            msg["To"] = recipient_email
            msg.set_content(body)
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            return True, "SMTP Live"
        except Exception as exc:
            return False, f"SMTP Error: {exc}"
    return True, "Demo Log Mode (Configure SMTP_HOST/USER/PASS for live email)"


def render_top_bar(user: dict) -> None:
    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %Y • %I:%M:%S %p IST")
    st.markdown(
        f"""
        <div class="top-status-bar">
            <span><strong>JECRC UNIVERSITY, JAIPUR</strong> — IntelliCampus AI</span>
            <span>{user['full_name']} ({user['role']}) • {ist_now}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_cards(items: list[tuple[str, str]]) -> None:
    cols = st.columns(len(items))
    for col, (label, val) in zip(cols, items):
        with col:
            st.markdown(
                f"""
                <div class="kpi-box">
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def students_to_df(rows: list[tuple]) -> pd.DataFrame:
    cols = [
        "ID",
        "Name",
        "Roll No",
        "Department",
        "Email",
        "I Sem %",
        "II Sem %",
        "End Term %",
        "Aggregate %",
        "Attendance %",
        "Study Hrs/Wk",
    ]
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(rows, columns=cols)
    df["Readiness Score"] = [
        predict_performance_fallback(r["Attendance %"], r["Aggregate %"], r["Study Hrs/Wk"])
        for _, r in df.iterrows()
    ]
    return df


def render_auth_screen() -> None:
    logo_src = _img_src_or_url("assets/jecrc_logo.png", JECRC_CREST_URL)
    campus_src = _img_src_or_url("assets/jecrc_campus.jpg", JECRC_CAMPUS_IMAGE_URL)

    left_col, _, right_col = st.columns([1.35, 0.12, 1.0])

    with left_col:
        st.markdown(
            f"""
            <div class="jecrc-header-row">
                <div class="jecrc-shield-box">
                    <img src="{logo_src}" alt="JECRC University" />
                </div>
                <div>
                    <h1 class="jecrc-uni-title">JECRC University</h1>
                    <p class="jecrc-uni-sub">Build Your World — Jaipur | NCR Alwar</p>
                </div>
            </div>
            <img src="{campus_src}" class="jecrc-campus-img" alt="JECRC University Campus" />
            <div class="jecrc-info-card">
                <div class="jecrc-info-addr">
                    JECRC University Campus: {CAMPUS_ADDRESS}
                </div>
                <div class="jecrc-info-motto">
                    Private University Estd. Under 2 (f) and 12(B) of UGC Act 1956 • Founded: 2012, Jaipur • Motto: Build Your World
                </div>
                <div class="jecrc-meta-line">
                    <span><strong>Phone:</strong> 091166 42285</span>
                    <span><strong>Hours:</strong> Opens at 8:00 AM</span>
                    <span><strong>School type:</strong> Private university</span>
                    <span><strong>Colors:</strong> White, Red</span>
                </div>
            </div>
            <div class="jecrc-social-row">
                <a class="jecrc-social-pill" href="https://www.instagram.com/jecrcuniversity/" target="_blank">Instagram</a>
                <a class="jecrc-social-pill" href="https://www.linkedin.com/school/jecrcuniversity/" target="_blank">Linkedin</a>
                <a class="jecrc-social-pill" href="https://www.youtube.com/@JECRCUniversityOfficial" target="_blank">YouTube</a>
                <a class="jecrc-social-pill" href="https://www.facebook.com/JECRCUniversity/" target="_blank">Facebook</a>
                <a class="jecrc-social-pill" href="https://x.com/JECRCUniversity" target="_blank">X</a>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        st.markdown("<br>", unsafe_allow_html=True)
        tab_login, tab_reg = st.tabs(["Login", "Register"])

        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Login")
                if submitted:
                    auth_user = verify_user(username, hash_password(password))
                    if auth_user:
                        st.session_state["user"] = auth_user
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")

            with st.expander("Demo Credentials"):
                st.write("**Admin:** `admin` / `admin123`")
                st.write("**Faculty:** `faculty` / `faculty123`")
                st.write("**Student:** `24bcan0260` / `student123`")

        with tab_reg:
            with st.form("register_form"):
                full_name = st.text_input("Full Name")
                reg_user = st.text_input("Username")
                reg_role = st.selectbox("Role", ["Student", "Faculty"])
                reg_roll = st.text_input("University Roll No (Required for Student)")
                reg_pw = st.text_input("Password", type="password")
                reg_btn = st.form_submit_button("Register")
                if reg_btn:
                    if not full_name.strip() or not reg_user.strip() or not reg_pw:
                        st.warning("Full Name, Username, and Password are required.")
                    else:
                        ok, msg = register_user(full_name, reg_user, hash_password(reg_pw), reg_role, reg_roll)
                        if ok:
                            st.success(f"{msg} Switch to the Login tab to sign in.")
                        else:
                            st.error(msg)


def render_analytics_overview(df: pd.DataFrame) -> None:
    total_students = len(df)
    avg_s1 = round(float(df["I Sem %"].mean()), 2) if total_students else 0.0
    avg_et = round(float(df["End Term %"].mean()), 2) if total_students else 0.0
    avg_att = round(float(df["Attendance %"].mean()), 2) if total_students else 0.0

    render_kpi_cards(
        [
            ("Total Students", str(total_students)),
            ("Avg I Sem Marks", f"{avg_s1}%"),
            ("Avg End Term Marks", f"{avg_et}%"),
            ("Avg Attendance", f"{avg_att}%"),
        ]
    )

    search_q = st.text_input("Search by Name, Roll No, or Department", placeholder="e.g., 24BCAN0260 or AI & DS")
    filtered = df.copy()
    if search_q.strip():
        q = search_q.strip().lower()
        filtered = filtered[
            filtered["Name"].astype(str).str.lower().str.contains(q, na=False)
            | filtered["Roll No"].astype(str).str.lower().str.contains(q, na=False)
            | filtered["Department"].astype(str).str.lower().str.contains(q, na=False)
        ]

    st.dataframe(filtered, use_container_width=True, hide_index=True)

    if not filtered.empty:
        chart_df = filtered.set_index("Roll No")[["I Sem %", "II Sem %", "End Term %", "Readiness Score"]]
        st.bar_chart(chart_df)

    st.download_button(
        "Export Cohort Records (CSV)",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="intellicampus_cohort_report.csv",
        mime="text/csv",
    )


def render_marks_and_csv_tab(can_manage: bool) -> None:
    st.subheader("Student Marks CRUD & Bulk CSV Ingestion")
    df = students_to_df(get_students())

    if not can_manage:
        st.dataframe(df, use_container_width=True, hide_index=True)
        return

    t_add, t_edit, t_csv = st.tabs(["Add Student Record", "Update / Delete Record", "Bulk CSV Import"])

    with t_add:
        with st.form("add_student_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            name = c1.text_input("Student Full Name")
            roll_no = c2.text_input("Roll Number")
            dept = c3.text_input("Department", value="BCA (AI & DS)")

            c4, c5, c6 = st.columns(3)
            email = c4.text_input("Student Email")
            att = c5.number_input("Attendance %", 0.0, 100.0, 80.0, 0.5)
            hours = c6.number_input("Weekly Study Hours", 0.0, 80.0, 12.0, 0.5)

            c7, c8, c9 = st.columns(3)
            s1 = c7.number_input("I Sem %", 0.0, 100.0, 75.0, 0.5)
            s2 = c8.number_input("II Sem %", 0.0, 100.0, 78.0, 0.5)
            et = c9.number_input("End Term %", 0.0, 100.0, 80.0, 0.5)

            if st.form_submit_button("Save Student Record"):
                if name.strip() and roll_no.strip():
                    add_student(name, roll_no, dept, att, None, hours, s1, s2, et, email)
                    st.success("Student record added and aggregate computed.")
                    st.rerun()
                else:
                    st.warning("Name and Roll Number are required.")

    with t_edit:
        if df.empty:
            st.info("No student records available to update.")
        else:
            options = {f"{r['Roll No']} — {r['Name']} (ID {r['ID']})": int(r["ID"]) for _, r in df.iterrows()}
            selected_label = st.selectbox("Select Student", list(options.keys()))
            sid = options[selected_label]
            row = df[df["ID"] == sid].iloc[0]

            with st.form("update_student_form"):
                u_email = st.text_input("Email", value=str(row["Email"]))
                u1, u2, u3 = st.columns(3)
                u_s1 = u1.number_input("I Sem %", 0.0, 100.0, float(row["I Sem %"]), 0.5)
                u_s2 = u2.number_input("II Sem %", 0.0, 100.0, float(row["II Sem %"]), 0.5)
                u_et = u3.number_input("End Term %", 0.0, 100.0, float(row["End Term %"]), 0.5)

                u4, u5 = st.columns(2)
                u_att = u4.number_input("Attendance %", 0.0, 100.0, float(row["Attendance %"]), 0.5)
                u_hrs = u5.number_input("Weekly Study Hours", 0.0, 80.0, float(row["Study Hrs/Wk"]), 0.5)

                col_save, col_del = st.columns(2)
                if col_save.form_submit_button("Update Marks & Attendance"):
                    update_student_marks(sid, u_s1, u_s2, u_et, u_att, u_hrs, u_email)
                    st.success("Student record updated.")
                    st.rerun()
                if col_del.form_submit_button("Delete Student Record"):
                    delete_student(sid)
                    st.warning("Student record deleted.")
                    st.rerun()

    with t_csv:
        template_csv = (
            "name,roll_no,department,email,sem1_marks,sem2_marks,end_term_marks,attendance,study_hours\n"
            "Rohan Sharma,24BCAN0261,BCA (AI & DS),rohan@jecrcu.edu.in,80,82,85,84,14\n"
        )
        st.download_button(
            "Download CSV Template",
            data=template_csv.encode("utf-8"),
            file_name="student_bulk_template.csv",
            mime="text/csv",
        )
        uploaded_file = st.file_uploader("Upload Student CSV", type=["csv"])
        if uploaded_file is not None:
            try:
                content = uploaded_file.getvalue().decode("utf-8")
                reader = csv.DictReader(io.StringIO(content))
                required_cols = {"name", "roll_no", "department"}
                headers = {h.strip().lower() for h in (reader.fieldnames or [])}
                if not required_cols.issubset(headers):
                    st.error(f"Missing mandatory columns. Required: {', '.join(sorted(required_cols))}")
                else:
                    inserted = 0
                    for r in reader:
                        norm = {k.strip().lower(): (v.strip() if v else "") for k, v in r.items() if k}
                        if not norm.get("name") or not norm.get("roll_no"):
                            continue
                        add_student(
                            name=norm["name"],
                            roll_no=norm["roll_no"],
                            department=norm.get("department") or "BCA (AI & DS)",
                            attendance=float(norm.get("attendance") or 80.0),
                            marks=float(norm["marks"]) if norm.get("marks") else None,
                            study_hours=float(norm.get("study_hours") or 12.0),
                            sem1_marks=float(norm.get("sem1_marks") or 75.0),
                            sem2_marks=float(norm.get("sem2_marks") or 78.0),
                            end_term_marks=float(norm.get("end_term_marks") or 80.0),
                            email=norm.get("email") or "",
                        )
                        inserted += 1
                    st.success(f"Imported {inserted} student record(s) into SQLite.")
                    st.rerun()
            except Exception as exc:
                st.error(f"CSV parsing error: {exc}")


def render_attendance_calculator() -> None:
    st.subheader("Attendance & Study Goal Calculator")
    c1, c2 = st.columns(2)
    with c1:
        attended = st.number_input("Classes Attended", 0, 500, 42, 1)
        total = st.number_input("Total Classes Conducted", 1, 500, 50, 1)
        target_choice = st.selectbox("Target Attendance (%)", ["75%", "80%", "85%", "Custom"])
        if target_choice == "Custom":
            target_pct = st.slider("Custom Target (%)", 50.0, 100.0, 75.0, 1.0)
        else:
            target_pct = float(target_choice.replace("%", ""))

    with c2:
        daily_study = st.slider("Daily Self-Study Target (Hours)", 0.5, 10.0, 2.5, 0.5)
        pct, status, count_val = compute_attendance_metrics(int(attended), int(total), float(target_pct))
        st.metric("Current Attendance", f"{pct}%", f"Weekly Study Target: {daily_study * 7:.1f} hrs")
        if status == "TARGET_ACHIEVED":
            st.success(f"Target achieved ({target_pct:.0f}%). Safe classes you can bunk: {count_val}")
        elif status == "SHORTFALL":
            st.error(f"Shortfall below {target_pct:.0f}%. Consecutive classes needed: {count_val}")
        else:
            st.info("Enter conducted classes to evaluate attendance.")


def render_student_portal(user: dict) -> None:
    default_roll = user.get("roll_no") or "24BCAN0260"
    roll_input = st.text_input("Your University Roll Number", value=default_roll)
    rec = get_student_by_roll(roll_input)

    if rec:
        _, s_name, s_roll, s_dept, s_email, s1, s2, et, agg, att, hrs = rec
        readiness = predict_performance_fallback(att, agg, hrs)
        render_kpi_cards(
            [
                ("Aggregate %", f"{agg}%"),
                ("Attendance %", f"{att}%"),
                ("Weekly Study", f"{hrs} hrs"),
                ("AI Readiness", f"{readiness}/100"),
            ]
        )

        sem_filter = st.selectbox("Semester Result View", ["All Semesters", "I Sem", "II Sem", "End Term"])
        if sem_filter == "I Sem":
            res_df = pd.DataFrame([{"Component": "I Sem", "Score %": s1, "Status": "Pass" if s1 >= 40 else "Improvement"}])
        elif sem_filter == "II Sem":
            res_df = pd.DataFrame([{"Component": "II Sem", "Score %": s2, "Status": "Pass" if s2 >= 40 else "Improvement"}])
        elif sem_filter == "End Term":
            res_df = pd.DataFrame([{"Component": "End Term", "Score %": et, "Status": "Pass" if et >= 40 else "Improvement"}])
        else:
            res_df = pd.DataFrame(
                [
                    {"Component": "I Sem", "Score %": s1, "Status": "Pass" if s1 >= 40 else "Improvement"},
                    {"Component": "II Sem", "Score %": s2, "Status": "Pass" if s2 >= 40 else "Improvement"},
                    {"Component": "End Term", "Score %": et, "Status": "Pass" if et >= 40 else "Improvement"},
                    {"Component": "Overall Aggregate", "Score %": agg, "Status": "Pass" if agg >= 40 else "Improvement"},
                ]
            )

        st.markdown('<div class="ic-card">', unsafe_allow_html=True)
        st.markdown(
            f"**Student:** {s_name} | **Roll No:** `{s_roll}` | **Department:** {s_dept} | **Email:** {s_email or 'N/A'}"
        )
        st.dataframe(res_df, use_container_width=True, hide_index=True)

        c_dl, c_pr = st.columns([1, 1])
        c_dl.download_button(
            "Download Semester Result CSV",
            data=res_df.to_csv(index=False).encode("utf-8"),
            file_name=f"marksheet_{s_roll}.csv",
            mime="text/csv",
        )
        if c_pr.button("Print Result Sheet"):
            components.html("<script>window.print();</script>", height=0)
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.warning("No student record found for this Roll Number yet.")

    render_attendance_calculator()


def render_timetable_and_assignments(user: dict, can_manage: bool) -> None:
    st.subheader("Departmental Timetable & Assignments Hub")
    t1, t2 = st.tabs(["Timetable", "Assignments & Submissions"])

    with t1:
        f1, f2 = st.columns(2)
        dept_filter = f1.selectbox("Filter Department", ["All", "BCA (AI & DS)", "B.Tech CSE", "MCA"])
        day_filter = f2.selectbox("Filter Day", ["All", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])

        slots = get_timetable_slots(dept_filter, day_filter)
        if slots:
            tt_df = pd.DataFrame(
                slots,
                columns=["ID", "Department", "Day", "Time Slot", "Subject", "Faculty", "Room", "Created By", "Created At"],
            )
            st.dataframe(tt_df, use_container_width=True, hide_index=True)
        else:
            st.info("No timetable entries match the current filter.")

        if can_manage:
            with st.form("add_tt_form", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                d_val = c1.text_input("Department", value="BCA (AI & DS)")
                day_val = c2.selectbox("Day of Week", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
                slot_val = c3.text_input("Time Slot", placeholder="11:00 AM - 12:00 PM")

                c4, c5, c6 = st.columns(3)
                subj_val = c4.text_input("Subject")
                fac_val = c5.text_input("Faculty Name", value=user["full_name"])
                room_val = c6.text_input("Room No", placeholder="Lab-204")

                if st.form_submit_button("Add Timetable Slot"):
                    if d_val.strip() and slot_val.strip() and subj_val.strip() and room_val.strip():
                        add_timetable_slot(d_val, day_val, slot_val, subj_val, fac_val, room_val, user["full_name"])
                        st.success("Timetable slot added.")
                        st.rerun()
                    else:
                        st.warning("Fill Department, Time Slot, Subject, and Room No.")

            if slots:
                del_id = st.number_input("Slot ID to Delete", min_value=1, step=1, key="del_tt_id")
                if st.button("Delete Timetable Slot"):
                    delete_timetable_slot(int(del_id))
                    st.rerun()

    with t2:
        assignments = get_assignments()
        if assignments:
            a_df = pd.DataFrame(
                assignments,
                columns=["ID", "Title", "Subject", "Department", "Due Date", "Description", "Posted By", "Created At"],
            )
            st.dataframe(a_df, use_container_width=True, hide_index=True)
        else:
            st.info("No assignments published yet.")

        if user["role"] == "Student" and assignments:
            a_map = {f"#{a[0]} — {a[1]} ({a[2]})": int(a[0]) for a in assignments}
            with st.form("submit_assignment_form", clear_on_submit=True):
                chosen_a = st.selectbox("Select Assignment", list(a_map.keys()))
                sub_note = st.text_input("Submission Link (GitHub / Drive) or Note")
                sub_status = st.selectbox("Status", ["Submitted", "Pending"])
                if st.form_submit_button("Submit Assignment"):
                    upsert_assignment_submission(
                        assignment_id=a_map[chosen_a],
                        student_username=user["username"],
                        student_name=user["full_name"],
                        roll_no=user.get("roll_no") or user["username"],
                        submission_note=sub_note,
                        status=sub_status,
                    )
                    st.success("Assignment submission recorded.")
                    st.rerun()

        if can_manage:
            with st.form("post_assignment_form", clear_on_submit=True):
                p1, p2, p3 = st.columns(3)
                a_title = p1.text_input("Assignment Title")
                a_subj = p2.text_input("Subject")
                a_due = p3.text_input("Due Date", placeholder="2026-12-15")
                a_dept = st.text_input("Target Department", value="BCA (AI & DS)")
                a_desc = st.text_area("Instructions / Description")
                if st.form_submit_button("Publish Assignment"):
                    if a_title.strip() and a_subj.strip() and a_due.strip():
                        add_assignment(a_title, a_subj, a_dept, a_due, a_desc, user["full_name"])
                        st.success("Assignment published.")
                        st.rerun()
                    else:
                        st.warning("Title, Subject, and Due Date are required.")

            if assignments:
                del_aid = st.number_input("Assignment ID to Delete", min_value=1, step=1, key="del_a_id")
                if st.button("Delete Assignment"):
                    delete_assignment(int(del_aid))
                    st.rerun()

            subs = get_assignment_submissions()
            if subs:
                st.markdown("**Student Submissions Log**")
                s_df = pd.DataFrame(
                    subs,
                    columns=["ID", "Assignment ID", "Username", "Student Name", "Roll No", "Link / Note", "Status", "Submitted At"],
                )
                st.dataframe(s_df, use_container_width=True, hide_index=True)


def render_notices_and_admin_tools(user: dict) -> None:
    role = user["role"]
    can_manage = role in {"Admin", "Faculty"}

    st.subheader("Campus Notice Board")
    cat_filter = st.selectbox("Category Filter", ["All", "General", "Academic", "Exam", "Event", "Urgent"])
    notices = get_notices()
    for n_id, title, cat, msg, posted_by, created_at in notices:
        if cat_filter != "All" and cat != cat_filter:
            continue
        st.markdown(
            f"""
            <div class="ic-card">
                <span class="notice-tag">{cat}</span>
                <h4 style="margin:4px 0;">{title}</h4>
                <p style="margin:4px 0;">{msg}</p>
                <small>Posted by {posted_by} • {created_at}</small>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if can_manage and st.button(f"Delete Notice #{n_id}", key=f"del_n_{n_id}"):
            delete_notice(n_id)
            st.rerun()

    if can_manage:
        with st.form("add_notice_form", clear_on_submit=True):
            n_title = st.text_input("Notice Title")
            n_cat = st.selectbox("Category", ["General", "Academic", "Exam", "Event", "Urgent"])
            n_msg = st.text_area("Notice Message")
            if st.form_submit_button("Publish Notice"):
                if n_title.strip() and n_msg.strip():
                    add_notice(n_title, n_cat, n_msg, user["full_name"])
                    st.success("Notice published.")
                    st.rerun()
                else:
                    st.warning("Title and Message are required.")

    if role == "Admin":
        st.divider()
        st.subheader("Administrator Governance: Users & SMTP Marks Dispatch")

        users = get_all_users()
        if users:
            u_df = pd.DataFrame(users, columns=["ID", "Full Name", "Username", "Role", "Roll No"])
            st.dataframe(u_df, use_container_width=True, hide_index=True)

            with st.form("role_mgmt_form"):
                rc1, rc2, rc3 = st.columns(3)
                target_uid = rc1.number_input("User ID", min_value=1, step=1)
                new_role = rc2.selectbox("Assign Role", ["Student", "Faculty", "Admin"])
                action_type = rc3.selectbox("Action", ["Update Role", "Delete Account"])
                if st.form_submit_button("Apply User Change"):
                    if action_type == "Delete Account" and int(target_uid) == int(user["id"]):
                        st.error("Cannot delete your own active Admin account.")
                    elif action_type == "Delete Account":
                        delete_user(int(target_uid))
                        st.warning("User account deleted.")
                        st.rerun()
                    else:
                        update_user_role(int(target_uid), new_role)
                        st.success("User role updated.")
                        st.rerun()

        st.markdown("**Send Marks Statement Email & Audit Log**")
        students_list = get_students()
        if students_list:
            s_options = {f"{s[2]} — {s[1]} ({s[4] or 'no-email'})": s for s in students_list}
            with st.form("send_email_form"):
                chosen_s = st.selectbox("Select Student Record", list(s_options.keys()))
                rec = s_options[chosen_s]
                recipient = st.text_input("Recipient Email", value=rec[4] or "student@jecrcu.edu.in")
                subject = st.text_input("Email Subject", value=f"Academic Performance Statement — {rec[2]} ({rec[1]})")
                body_default = (
                    f"Dear {rec[1]} ({rec[2]}),\n"
                    f"Department: {rec[3]}\n"
                    f"I Sem: {rec[5]}% | II Sem: {rec[6]}% | End Term: {rec[7]}%\n"
                    f"Overall Aggregate: {rec[8]}% | Attendance: {rec[9]}%\n"
                    f"Regards,\nIntelliCampus AI • JECRC University"
                )
                body = st.text_area("Email Body", value=body_default, height=130)
                if st.form_submit_button("Send & Log Statement"):
                    ok, mode_msg = send_marks_email(recipient, subject, body)
                    log_email(recipient, subject, body, mode_msg, user["full_name"])
                    if ok:
                        st.success(f"Recorded ({mode_msg}).")
                    else:
                        st.error(mode_msg)
                    st.rerun()

        logs = get_email_logs()
        if logs:
            st.dataframe(
                pd.DataFrame(logs, columns=["ID", "Recipient", "Subject", "Body", "Mode", "Sent By", "Sent At"]),
                use_container_width=True,
                hide_index=True,
            )


def render_password_panel(user: dict) -> None:
    st.subheader("Account & Password Settings")
    with st.form("pw_change_form", clear_on_submit=True):
        cur_pw = st.text_input("Current Password", type="password")
        new_pw = st.text_input("New Password", type="password")
        if st.form_submit_button("Update Password"):
            if not cur_pw or not new_pw:
                st.warning("Both current and new passwords are required.")
            else:
                ok, msg = update_user_password(user["id"], hash_password(cur_pw), hash_password(new_pw))
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)


def main() -> None:
    create_table()
    load_css("style.css")

    if "user" not in st.session_state:
        st.session_state["user"] = None

    user = st.session_state["user"]
    if not user:
        render_auth_screen()
        return

    role = user["role"]
    can_manage = role in {"Admin", "Faculty"}

    with st.sidebar:
        st.markdown(f"### {user['full_name']}")
        st.caption(f"Role: **{role}** | Username: `{user['username']}`")
        if role in {"Admin", "Faculty"}:
            nav = st.radio(
                "Navigation",
                ["Analytics & Roster", "Marks & CSV Hub", "Timetable & Assignments", "Notices & Admin", "Account Settings"],
            )
        else:
            nav = st.radio(
                "Navigation",
                ["My Result & Calculator", "Timetable & Assignments", "Notices", "Account Settings"],
            )

        st.divider()
        if st.button("Logout", use_container_width=True):
            st.session_state["user"] = None
            st.rerun()

    render_top_bar(user)

    if nav == "Analytics & Roster":
        render_analytics_overview(students_to_df(get_students()))
    elif nav == "Marks & CSV Hub":
        render_marks_and_csv_tab(can_manage)
    elif nav == "My Result & Calculator":
        render_student_portal(user)
    elif nav == "Timetable & Assignments":
        render_timetable_and_assignments(user, can_manage)
    elif nav == "Notices" or nav == "Notices & Admin":
        render_notices_and_admin_tools(user)
    elif nav == "Account Settings":
        render_password_panel(user)

    st.markdown(
        f"""
        <div class="ic-footer">
            <span>{CAMPUS_CONTACT}</span>
            <span>IntelliCampus AI • SQLite3 + Streamlit</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()