import base64
import csv
import hashlib
import io
import math
import os
import re
import smtplib
import sqlite3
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

BASE_DIR = Path(__file__).resolve().parent
EXT_DB_PATH = BASE_DIR / "intellicampus_features.db"

JECRC_CAMPUS_IMAGE_URL = (
    "https://lh3.googleusercontent.com/gps-cs-s/ANWiy9St2dE83jkzRz0u4DYJLq31LARJMb-8u1l8pVExgLPkY-ABLeQQ0qAZQenIh_8YIjQ79PCFizKKR-eW88GzIvkUeoVNVOo68plq-DADkPDfm3c-9ZPKFDz5_ZhJm3YtxY-WgG3GMQ=s1360-w1360-h1020-rw"
)

DEFAULT_JECRC_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" width="320" height="72" viewBox="0 0 320 72">
  <rect width="320" height="72" rx="10" fill="#ffffff"/>
  <path d="M22 12 H54 V38 C54 52 38 61 38 61 C38 61 22 52 22 38 Z" fill="#a81c24"/>
  <text x="38" y="41" font-family="Arial, sans-serif" font-size="14" font-weight="bold" fill="#ffffff" text-anchor="middle">JU</text>
  <text x="68" y="34" font-family="Georgia, serif" font-size="22" font-weight="bold" fill="#0b1d3a">JECRC</text>
  <text x="68" y="50" font-family="Arial, sans-serif" font-size="10" font-weight="bold" letter-spacing="2" fill="#475569">UNIVERSITY</text>
  <line x1="175" y1="14" x2="175" y2="58" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="190" y="34" font-family="Georgia, serif" font-size="18" font-weight="bold" fill="#0b1d3a">JECRC</text>
  <text x="190" y="50" font-family="Arial, sans-serif" font-size="10" font-weight="bold" letter-spacing="1.5" fill="#a81c24">HOSPITAL</text>
</svg>
""".strip()
DEFAULT_JECRC_LOGO_URI = "data:image/svg+xml;base64," + base64.b64encode(DEFAULT_JECRC_SVG.encode("utf-8")).decode("utf-8")

CAMPUS_ADDRESS = (
    "Plot No. IS-2036 to IS-2039, Ramchandrapura Industrial Area, "
    "Vidhani, Sitapura Extension, Jaipur–303905 Rajasthan, India"
)
CAMPUS_CONTACT = (
    "JECRC University, Jaipur • Department of Computer Applications • "
    "+91-141-2770232 • info@jecrcu.edu.in"
)

GALLERY_SEED_ITEMS = [
    (
        "JECRC Main Campus Lawn & Academic Blocks",
        "2026-11-20",
        "JECRC University Campus, Jaipur",
        "Panoramic campus view featuring red-brick academic blocks, green lawns, and clear skies.",
        "assets/Background-Image-1717604508612.jpg",
    ),
    (
        "Campus Talk & Panel Session",
        "2026-10-15",
        "JECRC Auditorium, Jaipur",
        "Interactive campus session and stage conversation with guests and students.",
        "assets/images (6).jpg",
    ),
    (
        "JECRC Incubation Centre & Innovation Mentorship",
        "2026-09-20",
        "JECRC Incubation Centre, Jaipur",
        "Mentorship, venture ideation, scalability, and startup innovation team at JECRC.",
        "assets/images (5).jpg",
    ),
    (
        "Freshers 2026 — Save the Date (10 Oct 2026)",
        "2026-10-10",
        "JECRC University Campus, Jaipur",
        "Official Freshers 2026 celebration announcement and student welcome event.",
        "assets/images (4).jpg",
    ),
    (
        "Rhythm '26 — Cultural Night Highlights",
        "2026-03-14",
        "Main Stage, JECRC University",
        "Live performances and stage highlights from Rhythm '26 at JECRC University.",
        "assets/images (3).jpg",
    ),
    (
        "JU Rhythm 25 — Beats of Imagination",
        "2025-03-04",
        "JECRC University, Jaipur",
        "Cultural fest poster (4th–6th March 2025) presented with JMCH and Student Council.",
        "assets/images (2).jpg",
    ),
    (
        "Innov8 Tech Fest — Hackathon, Code o Mania & E-Sports",
        "2023-09-26",
        "JECRC University, Jaipur",
        "Multi-track technical fest featuring Hackathon, Code o Mania, E-Sports, Workshops, Graphic Con, CyberBytes, and Code Hunt.",
        "assets/images (1).jpg",
    ),
    (
        "Literature & Dialogue Session — Of Words",
        "2026-01-22",
        "JECRC University Stage, Jaipur",
        "Stage conversation on literature, expression, and ideas at JECRC University.",
        "assets/images.jpg",
    ),
]

st.set_page_config(
    page_title="IntelliCampus AI | JECRC University",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _ist_now_str() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %Y %I:%M %p IST")


def _seed_gallery_rows(conn: sqlite3.Connection) -> None:
    conn.executemany(
        """
        INSERT INTO campus_events (title, event_date, venue, description, image_url, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [(t, d, v, desc, img, "JECRC Gallery") for t, d, v, desc, img in GALLERY_SEED_ITEMS],
    )


def reseed_default_gallery() -> None:
    with sqlite3.connect(EXT_DB_PATH) as conn:
        conn.execute("DELETE FROM campus_events")
        _seed_gallery_rows(conn)
        conn.commit()


def init_extended_db() -> None:
    with sqlite3.connect(EXT_DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS project_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_username TEXT NOT NULL,
                student_name TEXT NOT NULL,
                roll_no TEXT NOT NULL,
                project_title TEXT NOT NULL,
                repo_link TEXT,
                abstract TEXT,
                mentor_name TEXT DEFAULT 'Unassigned',
                project_marks REAL DEFAULT 0.0,
                progress_report TEXT DEFAULT 'Submitted — awaiting mentor review.',
                updated_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS project_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                sender_name TEXT NOT NULL,
                sender_role TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS parent_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT NOT NULL,
                student_name TEXT NOT NULL,
                parent_email TEXT,
                sender_name TEXT NOT NULL,
                sender_role TEXT NOT NULL,
                msg_type TEXT NOT NULL,
                fee_due REAL DEFAULT 0.0,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS admission_queries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                applicant_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT,
                program TEXT NOT NULL,
                query_text TEXT NOT NULL,
                status TEXT DEFAULT 'Open',
                staff_reply TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS campus_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                event_date TEXT NOT NULL,
                venue TEXT NOT NULL,
                description TEXT NOT NULL,
                image_url TEXT,
                created_by TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS rag_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_name TEXT NOT NULL,
                chunk_text TEXT NOT NULL,
                uploaded_by TEXT NOT NULL,
                uploaded_at TEXT NOT NULL
            )
            """
        )
        cur.execute("SELECT COUNT(*) FROM campus_events")
        if cur.fetchone()[0] == 0:
            _seed_gallery_rows(conn)
        conn.commit()


def load_css(path_str: str = "style.css") -> None:
    css_file = Path(path_str)
    if not css_file.is_absolute():
        css_file = BASE_DIR / css_file
    if css_file.exists():
        st.markdown(f"<style>{css_file.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _img_src_or_url(local_candidates: list[str], fallback_url: str) -> str:
    assets_dir = BASE_DIR / "assets"
    assets_files = {p.name.lower(): p for p in assets_dir.iterdir() if p.is_file()} if assets_dir.exists() else {}

    for candidate in local_candidates:
        p = Path(candidate)
        if not p.is_absolute():
            p = BASE_DIR / p
        matched = p if (p.exists() and p.is_file()) else assets_files.get(p.name.lower())
        if matched and matched.exists() and matched.is_file():
            ext = matched.suffix.lower().lstrip(".") or "jpeg"
            if ext == "jpg":
                ext = "jpeg"
            elif ext == "svg":
                ext = "svg+xml"
            b64 = base64.b64encode(matched.read_bytes()).decode("utf-8")
            return f"data:image/{ext};base64,{b64}"
    return fallback_url


def _resolve_gallery_media(media_ref: str) -> str:
    fallback_campus = _img_src_or_url(
        ["assets/Background-Image-1717604508612.jpg", "assets/jecrc_campus.jpg"],
        JECRC_CAMPUS_IMAGE_URL,
    )
    if not media_ref:
        return fallback_campus
    if media_ref.startswith(("http://", "https://", "data:image/")):
        return media_ref
    return _img_src_or_url(
        [media_ref, f"assets/{media_ref}"],
        fallback_campus,
    )


def _uploaded_image_to_data_uri(uploaded_file) -> str:
    raw = uploaded_file.getvalue()
    ext = Path(uploaded_file.name).suffix.lower().lstrip(".") or "jpeg"
    if ext == "jpg":
        ext = "jpeg"
    b64 = base64.b64encode(raw).decode("utf-8")
    return f"data:image/{ext};base64,{b64}"


def delete_campus_event(event_id: int) -> None:
    with sqlite3.connect(EXT_DB_PATH) as conn:
        conn.execute("DELETE FROM campus_events WHERE id = ?", (int(event_id),))
        conn.commit()


def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def predict_performance_fallback(att: float, marks: float, hours: float) -> float:
    return round(
        (float(att) * 0.40)
        + (float(marks) * 0.45)
        + (min(float(hours) * 2.5, 100.0) * 0.15),
        1,
    )


def classify_student_risk(att: float, agg: float, readiness: float) -> tuple[str, str]:
    if att < 75.0 or agg < 55.0 or readiness < 60.0:
        if att < 75.0:
            return "At Risk", f"Boost attendance from {att:.1f}% to >=75% first."
        if agg < 55.0:
            return "At Risk", f"Raise aggregate from {agg:.1f}% via targeted lab/exam prep."
        return "At Risk", "Increase weekly study hours and attend extra doubt sessions."
    if att < 82.0 or agg < 70.0 or readiness < 75.0:
        return "Watchlist", "Steady progress—push attendance above 82% and revise weekly."
    return "On Track", "Strong standing—maintain consistency and mentor peers."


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
            <span>JECRC UNIVERSITY, JAIPUR — IntelliCampus AI</span>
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
        return pd.DataFrame(columns=cols + ["Readiness Score", "Risk Tier", "Mentor Tip"])
    df = pd.DataFrame(rows, columns=cols)
    readiness_list: list[float] = []
    tier_list: list[str] = []
    tip_list: list[str] = []

    for _, r in df.iterrows():
        att_val = float(r["Attendance %"])
        agg_val = float(r["Aggregate %"])
        hrs_val = float(r["Study Hrs/Wk"])
        score = predict_performance_fallback(att_val, agg_val, hrs_val)
        tier, tip = classify_student_risk(att_val, agg_val, score)
        readiness_list.append(score)
        tier_list.append(tier)
        tip_list.append(tip)

    df["Readiness Score"] = readiness_list
    df["Risk Tier"] = tier_list
    df["Mentor Tip"] = tip_list
    return df


def render_student_table_with_bars(df: pd.DataFrame) -> None:
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Attendance %": st.column_config.ProgressColumn(
                "Attendance %", min_value=0, max_value=100, format="%.1f%%"
            ),
            "Aggregate %": st.column_config.ProgressColumn(
                "Aggregate %", min_value=0, max_value=100, format="%.1f%%"
            ),
            "Readiness Score": st.column_config.ProgressColumn(
                "AI Readiness", min_value=0, max_value=100, format="%.1f / 100"
            ),
        },
    )


def render_auth_screen() -> None:
    logo_src = _img_src_or_url(
        [
            "assets/jecrc_logo.jpg",
            "assets/jecrc_logo.png",
            "assets/jecrc_logo.jpeg",
            "assets/jecrc logo.jpg",
            "assets/logo.png",
            "assets/logo.jpg",
        ],
        DEFAULT_JECRC_LOGO_URI,
    )
    campus_src = _img_src_or_url(
        [
            "assets/Background-Image-1717604508612.jpg",
            "assets/jecrc_campus.jpg",
            "assets/jecrc_campus.png",
            "assets/campus.jpg",
        ],
        JECRC_CAMPUS_IMAGE_URL,
    )

    left_col, _, right_col = st.columns([1.35, 0.12, 1.0])

    with left_col:
        st.markdown(
            f"""
            <div class="jecrc-header-row">
                <div class="jecrc-shield-box">
                    <img src="{logo_src}" alt="JECRC University Logo" onerror="this.onerror=null;this.src='{DEFAULT_JECRC_LOGO_URI}';" />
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
                <div class="jecrc-enrollment-line">
                    <strong>Total enrollment:</strong> 5,212 (2026)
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
        tab_login, tab_reg, tab_adm = st.tabs(["Login", "Register", "Admission Query"])

        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("Login"):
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
                if st.form_submit_button("Register"):
                    if not full_name.strip() or not reg_user.strip() or not reg_pw:
                        st.warning("Full Name, Username, and Password are required.")
                    else:
                        ok, msg = register_user(full_name, reg_user, hash_password(reg_pw), reg_role, reg_roll)
                        if ok:
                            st.success(f"{msg} Switch to the Login tab to sign in.")
                        else:
                            st.error(msg)

        with tab_adm:
            with st.form("public_admission_query", clear_on_submit=True):
                st.markdown("**Want to Take Admission at JECRC University?**")
                a_name = st.text_input("Applicant Full Name")
                a_phone = st.text_input("Mobile Number")
                a_email = st.text_input("Email Address")
                a_prog = st.selectbox(
                    "Preferred Program",
                    ["BCA (AI & Data Science)", "B.Tech (CSE / AI)", "MCA", "B.Sc / BBA / Other"],
                )
                a_q = st.text_area("Your Admission Query / Scholarship or Eligibility Question")
                if st.form_submit_button("Submit Admission Query"):
                    if a_name.strip() and a_phone.strip() and a_q.strip():
                        with sqlite3.connect(EXT_DB_PATH) as conn:
                            conn.execute(
                                """
                                INSERT INTO admission_queries (applicant_name, phone, email, program, query_text, created_at)
                                VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (a_name.strip(), a_phone.strip(), a_email.strip(), a_prog, a_q.strip(), _ist_now_str()),
                            )
                            conn.commit()
                        st.success("Admission query submitted! Our admissions team will reach out shortly.")
                    else:
                        st.warning("Please enter your Name, Mobile Number, and Query.")

    st.divider()
    render_events_and_gallery(can_manage=False, actor_name="Guest")


def render_analytics_overview(df: pd.DataFrame) -> None:
    total_students = len(df)
    avg_s1 = round(float(df["I Sem %"].mean()), 2) if total_students else 0.0
    avg_att = round(float(df["Attendance %"].mean()), 2) if total_students else 0.0
    at_risk_count = int((df["Risk Tier"] == "At Risk").sum()) if total_students else 0

    render_kpi_cards(
        [
            ("Total Students", str(total_students)),
            ("Avg I Sem Marks", f"{avg_s1}%"),
            ("Avg Attendance", f"{avg_att}%"),
            ("At-Risk Alerts", str(at_risk_count)),
        ]
    )

    f_col1, f_col2 = st.columns([2, 1])
    search_q = f_col1.text_input("Search by Name, Roll No, or Department", placeholder="e.g., 24BCAN0260 or AI & DS")
    risk_filter = f_col2.selectbox("Risk Tier Filter", ["All", "At Risk", "Watchlist", "On Track"])

    filtered = df.copy()
    if risk_filter != "All":
        filtered = filtered[filtered["Risk Tier"] == risk_filter]
    if search_q.strip():
        q = search_q.strip().lower()
        filtered = filtered[
            filtered["Name"].astype(str).str.lower().str.contains(q, na=False)
            | filtered["Roll No"].astype(str).str.lower().str.contains(q, na=False)
            | filtered["Department"].astype(str).str.lower().str.contains(q, na=False)
        ]

    render_student_table_with_bars(filtered)

    if not filtered.empty:
        c1, c2 = st.columns(2)
        with c1:
            st.caption("Semester & AI Readiness Comparison")
            st.bar_chart(filtered.set_index("Roll No")[["I Sem %", "II Sem %", "End Term %", "Readiness Score"]])
        with c2:
            st.caption("Cohort Risk Tier Breakdown")
            st.bar_chart(filtered["Risk Tier"].value_counts().rename_axis("Risk Tier").to_frame("Students"))

    st.download_button(
        "Export Cohort Records (CSV)",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="intellicampus_cohort_report.csv",
        mime="text/csv",
    )


def render_risk_mentor(df: pd.DataFrame, default_roll: str | None = None) -> None:
    st.subheader("AI Academic Risk & What-If Mentor")
    base_att, base_agg, base_hrs = 72.0, 68.0, 10.0

    if not df.empty:
        roll_labels = [f"{r['Roll No']} — {r['Name']} ({r['Risk Tier']})" for _, r in df.iterrows()]
        default_idx = 0
        if default_roll:
            for idx, r in df.iterrows():
                if str(r["Roll No"]).strip().lower() == default_roll.strip().lower():
                    default_idx = int(idx)
                    break

        selected_label = st.selectbox("Load Student Baseline", roll_labels, index=default_idx)
        chosen_row = df.iloc[roll_labels.index(selected_label)]
        base_att = float(chosen_row["Attendance %"])
        base_agg = float(chosen_row["Aggregate %"])
        base_hrs = float(chosen_row["Study Hrs/Wk"])

        st.markdown(
            f"""
            <div class="ic-card">
                <span class="gold-text">Baseline ({chosen_row['Roll No']}):</span>
                Risk Tier <span class="gold-text">{chosen_row['Risk Tier']}</span> •
                Readiness <span class="gold-text">{chosen_row['Readiness Score']}/100</span><br>
                <span>{chosen_row['Mentor Tip']}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    s1, s2, s3 = st.columns(3)
    sim_att = s1.slider("Simulated Attendance %", 0.0, 100.0, float(base_att), 0.5)
    sim_agg = s2.slider("Simulated Aggregate Marks %", 0.0, 100.0, float(base_agg), 0.5)
    sim_hrs = s3.slider("Simulated Study Hrs / Week", 0.0, 50.0, float(base_hrs), 0.5)

    sim_score = predict_performance_fallback(sim_att, sim_agg, sim_hrs)
    sim_tier, sim_tip = classify_student_risk(sim_att, sim_agg, sim_score)
    base_score = predict_performance_fallback(base_att, base_agg, base_hrs)
    delta_score = round(sim_score - base_score, 1)

    m1, m2, m3 = st.columns(3)
    m1.metric("Simulated AI Readiness", f"{sim_score}/100", f"{delta_score:+.1f} vs baseline")
    m2.metric("Simulated Risk Tier", sim_tier)
    m3.metric("Attendance Threshold", "Safe (>=75%)" if sim_att >= 75 else "Below 75%")

    if sim_tier == "On Track":
        st.success(f"{sim_tier}: {sim_tip}")
    elif sim_tier == "Watchlist":
        st.warning(f"{sim_tier}: {sim_tip}")
    else:
        st.error(f"{sim_tier}: {sim_tip}")


def render_projects_and_mentor_chat(user: dict, can_manage: bool) -> None:
    st.subheader("Submitted Projects, Mentor Evaluation & Live Chat")

    if user["role"] == "Student":
        with st.form("submit_project_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            p_title = c1.text_input("Project Title")
            p_repo = c2.text_input("GitHub / Demo / Report Link")
            p_roll = st.text_input("Roll Number", value=user.get("roll_no") or "24BCAN0260")
            p_abs = st.text_area("Project Abstract & Current Progress")
            if st.form_submit_button("Submit Project"):
                if p_title.strip():
                    with sqlite3.connect(EXT_DB_PATH) as conn:
                        conn.execute(
                            """
                            INSERT INTO project_submissions
                            (student_username, student_name, roll_no, project_title, repo_link, abstract, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                user["username"],
                                user["full_name"],
                                p_roll.strip(),
                                p_title.strip(),
                                p_repo.strip(),
                                p_abs.strip(),
                                _ist_now_str(),
                            ),
                        )
                        conn.commit()
                    st.success("Project submitted for mentor review!")
                    st.rerun()
                else:
                    st.warning("Project Title is required.")

    with sqlite3.connect(EXT_DB_PATH) as conn:
        proj_rows = conn.execute(
            """
            SELECT id, student_username, student_name, roll_no, project_title, repo_link,
                   abstract, mentor_name, project_marks, progress_report, updated_at
            FROM project_submissions ORDER BY id DESC
            """
        ).fetchall()

    if not proj_rows:
        st.info("No projects submitted yet.")
        return

    proj_df = pd.DataFrame(
        proj_rows,
        columns=[
            "ID",
            "Username",
            "Student",
            "Roll No",
            "Project Title",
            "Link",
            "Abstract",
            "Mentor",
            "Marks",
            "Progress Report",
            "Updated At",
        ],
    )
    st.dataframe(proj_df, use_container_width=True, hide_index=True)

    if can_manage:
        st.markdown("### Mentor: Update Project Marks & Progress Report")
        p_map = {f"#{r[0]} — {r[4]} ({r[2]} / {r[3]})": r for r in proj_rows}
        chosen_p_key = st.selectbox("Select Submitted Project to Grade", list(p_map.keys()), key="grade_proj_sel")
        p_rec = p_map[chosen_p_key]

        with st.form("mentor_grade_form"):
            gm1, gm2 = st.columns(2)
            new_marks = gm1.number_input("Project Marks (/ 100)", 0.0, 100.0, float(p_rec[8] or 0.0), 1.0)
            mentor_nm = gm2.text_input("Mentor Name", value=p_rec[7] if p_rec[7] != "Unassigned" else user["full_name"])
            new_rep = st.text_area("Progress Report & Feedback", value=str(p_rec[9] or ""))
            if st.form_submit_button("Save Marks & Progress Report"):
                with sqlite3.connect(EXT_DB_PATH) as conn:
                    conn.execute(
                        """
                        UPDATE project_submissions
                        SET project_marks = ?, mentor_name = ?, progress_report = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (new_marks, mentor_nm.strip(), new_rep.strip(), _ist_now_str(), int(p_rec[0])),
                    )
                    conn.commit()
                st.success("Project marks and progress report updated!")
                st.rerun()

    st.markdown("### Mentor ↔ Student Project Chat")
    chat_map = {f"#{r[0]} — {r[4]} ({r[2]})": int(r[0]) for r in proj_rows}
    selected_chat_label = st.selectbox("Open Project Thread", list(chat_map.keys()), key="chat_proj_sel")
    active_pid = chat_map[selected_chat_label]

    with sqlite3.connect(EXT_DB_PATH) as conn:
        msgs = conn.execute(
            "SELECT sender_name, sender_role, message, created_at FROM project_messages WHERE project_id = ? ORDER BY id ASC",
            (active_pid,),
        ).fetchall()

    for s_name, s_role, s_msg, s_time in msgs:
        st.markdown(
            f"""
            <div class="ic-card">
                <span class="gold-text">{s_name} ({s_role})</span> • <small>{s_time}</small><br>
                <span>{s_msg}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.form("send_proj_msg_form", clear_on_submit=True):
        chat_txt = st.text_input("Write a message to mentor / student")
        if st.form_submit_button("Send Project Message"):
            if chat_txt.strip():
                with sqlite3.connect(EXT_DB_PATH) as conn:
                    conn.execute(
                        """
                        INSERT INTO project_messages (project_id, sender_name, sender_role, message, created_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (active_pid, user["full_name"], user["role"], chat_txt.strip(), _ist_now_str()),
                    )
                    conn.commit()
                st.rerun()


def render_parent_connect(user: dict, can_manage: bool) -> None:
    st.subheader("Parent Connect — Chat, Marksheet, Progress Report & Fee Dues")
    students_list = get_students()

    default_roll = user.get("roll_no") or (students_list[0][2] if students_list else "24BCAN0260")
    roll_choices = [s[2] for s in students_list] if students_list else [default_roll]
    if default_roll not in roll_choices:
        roll_choices.insert(0, default_roll)

    selected_roll = st.selectbox("Student Roll Number", roll_choices, key="parent_roll_sel")
    s_rec = get_student_by_roll(selected_roll)
    s_name = s_rec[1] if s_rec else selected_roll
    s_email = s_rec[4] if s_rec and s_rec[4] else ""

    if can_manage:
        with st.form("parent_dispatch_form", clear_on_submit=True):
            st.markdown(f"**Send Update to Parent of {s_name} (`{selected_roll}`)**")
            d1, d2, d3 = st.columns(3)
            msg_type = d1.selectbox("Update Category", ["General Chat", "Marksheet", "Progress Report", "Fee Dues"])
            fee_due_val = d2.number_input("Pending Fee Dues (₹)", 0.0, 500000.0, 0.0, 500.0)
            parent_mail = d3.text_input("Parent / Student Email (Optional SMTP)", value=s_email)
            also_email = st.checkbox("Also send via Email (SMTP / Demo Log)")

            default_body = ""
            if s_rec:
                default_body = (
                    f"Student: {s_rec[1]} ({s_rec[2]}) | Dept: {s_rec[3]}\n"
                    f"I Sem: {s_rec[5]}% | II Sem: {s_rec[6]}% | End Term: {s_rec[7]}% | Aggregate: {s_rec[8]}%\n"
                    f"Attendance: {s_rec[9]}% | Study Hrs/Wk: {s_rec[10]}"
                )

            body_msg = st.text_area("Message / Report / Fee Notice", value=default_body, height=110)

            if st.form_submit_button("Send Parent Update"):
                if body_msg.strip():
                    final_note = body_msg.strip()
                    if msg_type == "Fee Dues":
                        final_note = f"Fee Dues: ₹{fee_due_val:,.2f} — {final_note}"
                    with sqlite3.connect(EXT_DB_PATH) as conn:
                        conn.execute(
                            """
                            INSERT INTO parent_messages
                            (roll_no, student_name, parent_email, sender_name, sender_role, msg_type, fee_due, message, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                selected_roll,
                                s_name,
                                parent_mail.strip(),
                                user["full_name"],
                                user["role"],
                                msg_type,
                                float(fee_due_val),
                                final_note,
                                _ist_now_str(),
                            ),
                        )
                        conn.commit()
                    if also_email and parent_mail.strip():
                        ok, mode = send_marks_email(
                            parent_mail.strip(),
                            f"JECRC University Parent Update [{msg_type}] — {s_name} ({selected_roll})",
                            final_note,
                        )
                        log_email(parent_mail.strip(), f"[{msg_type}] {selected_roll}", final_note, mode, user["full_name"])
                    st.success(f"{msg_type} update shared with parent!")
                    st.rerun()
                else:
                    st.warning("Please enter a message.")
    else:
        with st.form("parent_reply_form", clear_on_submit=True):
            reply_txt = st.text_input("Send Message from Parent / Student to Teacher")
            if st.form_submit_button("Post Message"):
                if reply_txt.strip():
                    with sqlite3.connect(EXT_DB_PATH) as conn:
                        conn.execute(
                            """
                            INSERT INTO parent_messages
                            (roll_no, student_name, parent_email, sender_name, sender_role, msg_type, fee_due, message, created_at)
                            VALUES (?, ?, ?, ?, ?, 'General Chat', 0.0, ?, ?)
                            """,
                            (
                                selected_roll,
                                s_name,
                                s_email,
                                user["full_name"],
                                user["role"],
                                reply_txt.strip(),
                                _ist_now_str(),
                            ),
                        )
                        conn.commit()
                    st.rerun()

    with sqlite3.connect(EXT_DB_PATH) as conn:
        p_rows = conn.execute(
            """
            SELECT sender_name, sender_role, msg_type, fee_due, message, created_at
            FROM parent_messages WHERE roll_no = ? ORDER BY id DESC
            """,
            (selected_roll,),
        ).fetchall()

    st.markdown("### Parent Communication & Dues Feed")
    if not p_rows:
        st.info("No messages or fee/report updates for this Roll Number yet.")
    else:
        for s_nm, s_rl, m_tp, f_due, m_txt, m_tm in p_rows:
            due_badge = f" • Due: ₹{f_due:,.2f}" if m_tp == "Fee Dues" else ""
            st.markdown(
                f"""
                <div class="ic-card">
                    <span class="notice-tag">{m_tp}{due_badge}</span><br>
                    <span class="gold-text">{s_nm} ({s_rl})</span> • <small>{m_tm}</small><br>
                    <p style="margin:6px 0 0 0; white-space:pre-line;">{m_txt}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_admissions_and_events(user: dict, can_manage: bool) -> None:
    st.subheader("Admissions Desk, Campus Events & Photo Gallery")
    t1, t2 = st.tabs(["Admission Queries", "Events & Photo Gallery"])

    with t1:
        if not can_manage:
            with st.form("auth_adm_query", clear_on_submit=True):
                q_prog = st.selectbox("Program", ["BCA (AI & Data Science)", "B.Tech (CSE / AI)", "MCA", "Other"])
                q_phone = st.text_input("Contact Number")
                q_text = st.text_area("Admission / Program Query")
                if st.form_submit_button("Submit Query"):
                    if q_phone.strip() and q_text.strip():
                        with sqlite3.connect(EXT_DB_PATH) as conn:
                            conn.execute(
                                """
                                INSERT INTO admission_queries (applicant_name, phone, email, program, query_text, created_at)
                                VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (user["full_name"], q_phone.strip(), "", q_prog, q_text.strip(), _ist_now_str()),
                            )
                            conn.commit()
                        st.success("Query submitted.")
                        st.rerun()

        with sqlite3.connect(EXT_DB_PATH) as conn:
            q_rows = conn.execute(
                """
                SELECT id, applicant_name, phone, email, program, query_text, status, staff_reply, created_at
                FROM admission_queries ORDER BY id DESC
                """
            ).fetchall()

        if q_rows:
            st.dataframe(
                pd.DataFrame(
                    q_rows,
                    columns=["ID", "Applicant", "Phone", "Email", "Program", "Query", "Status", "Reply", "Submitted At"],
                ),
                use_container_width=True,
                hide_index=True,
            )
            if can_manage:
                q_ids = [int(r[0]) for r in q_rows]
                with st.form("reply_adm_form"):
                    rc1, rc2 = st.columns(2)
                    qid = rc1.selectbox("Query ID", q_ids)
                    q_status = rc2.selectbox("Status", ["Open", "Contacted", "Admitted"])
                    q_reply = st.text_input("Admissions Counselor Reply")
                    if st.form_submit_button("Update Query"):
                        with sqlite3.connect(EXT_DB_PATH) as conn:
                            conn.execute(
                                "UPDATE admission_queries SET status = ?, staff_reply = ? WHERE id = ?",
                                (q_status, q_reply.strip(), qid),
                            )
                            conn.commit()
                        st.success("Query updated.")
                        st.rerun()
        else:
            st.info("No admission queries recorded yet.")

    with t2:
        render_events_and_gallery(can_manage=can_manage, actor_name=user["full_name"])


def render_events_and_gallery(can_manage: bool, actor_name: str) -> None:
    st.markdown("### Campus Events & Gallery Box")
    if can_manage:
        if st.button("Reset & Load All 8 Default Gallery Photos", key="reseed_gallery_btn"):
            reseed_default_gallery()
            st.success("Gallery reset with all 8 default JECRC photos.")
            st.rerun()

        with st.form("add_event_form", clear_on_submit=True):
            ec1, ec2, ec3 = st.columns(3)
            ev_title = ec1.text_input("Event / Photo Title")
            ev_date = ec2.text_input("Event Date", placeholder="2026-12-28")
            ev_venue = ec3.text_input("Venue", value="JECRC University, Jaipur")
            ev_upload = st.file_uploader("Upload Gallery Photo", type=["jpg", "jpeg", "png", "webp"])
            ev_img = st.text_input("Or Paste Photo URL (Optional)", value="")
            ev_desc = st.text_area("Event / Photo Caption")
            if st.form_submit_button("Add to Campus Gallery"):
                if ev_title.strip() and ev_date.strip():
                    if ev_upload is not None:
                        media_val = _uploaded_image_to_data_uri(ev_upload)
                    elif ev_img.strip():
                        media_val = ev_img.strip()
                    else:
                        media_val = _img_src_or_url(
                            ["assets/Background-Image-1717604508612.jpg"],
                            JECRC_CAMPUS_IMAGE_URL,
                        )

                    with sqlite3.connect(EXT_DB_PATH) as conn:
                        conn.execute(
                            """
                            INSERT INTO campus_events (title, event_date, venue, description, image_url, created_by)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                ev_title.strip(),
                                ev_date.strip(),
                                ev_venue.strip(),
                                ev_desc.strip(),
                                media_val,
                                actor_name,
                            ),
                        )
                        conn.commit()
                    st.success("Gallery item added!")
                    st.rerun()
                else:
                    st.warning("Title and Date are required.")

    with sqlite3.connect(EXT_DB_PATH) as conn:
        ev_rows = conn.execute(
            "SELECT id, title, event_date, venue, description, image_url, created_by FROM campus_events ORDER BY id DESC"
        ).fetchall()

    if not ev_rows:
        st.info("No campus events or photos in the gallery yet.")
        return

    cols = st.columns(2)
    for idx, (ev_id, e_title, e_date, e_venue, e_desc, e_img, e_by) in enumerate(ev_rows):
        img_src = _resolve_gallery_media(e_img or "")
        with cols[idx % 2]:
            st.markdown(
                f"""
                <div class="ic-card">
                    <img src="{img_src}" style="width:100%; height:220px; object-fit:cover; border-radius:8px; margin-bottom:10px;" alt="{e_title}" />
                    <div class="gold-text" style="font-size:1.05rem;">{e_title}</div>
                    <small>{e_date} • {e_venue} • By {e_by}</small>
                    <p style="margin:6px 0 0 0;">{e_desc}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if can_manage and st.button(f"Delete Item #{ev_id}", key=f"del_ev_{ev_id}"):
                delete_campus_event(int(ev_id))
                st.rerun()


def _extract_uploaded_text(uploaded) -> str:
    name = uploaded.name.lower()
    raw_bytes = uploaded.getvalue()
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(raw_bytes))
            return "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            return raw_bytes.decode("utf-8", errors="ignore")
    return raw_bytes.decode("utf-8", errors="ignore")


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        chunks.append(cleaned[start:end])
        if end == len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


def render_college_rag(user: dict) -> None:
    st.subheader("RAG Over Real College Documents")
    st.caption("Upload college notices, syllabi, rules, or circulars (.txt, .md, .csv, .pdf) and query them with grounded excerpts.")

    rag_file = st.file_uploader("Upload College Document", type=["txt", "md", "csv", "pdf"], key="rag_uploader")
    if rag_file is not None and st.button("Index Document into Knowledge Base"):
        extracted = _extract_uploaded_text(rag_file)
        chunks = _chunk_text(extracted)
        if not chunks:
            st.warning("No readable text found in the uploaded file.")
        else:
            with sqlite3.connect(EXT_DB_PATH) as conn:
                conn.executemany(
                    "INSERT INTO rag_documents (doc_name, chunk_text, uploaded_by, uploaded_at) VALUES (?, ?, ?, ?)",
                    [(rag_file.name, ch, user["full_name"], _ist_now_str()) for ch in chunks],
                )
                conn.commit()
            st.success(f"Indexed {len(chunks)} chunk(s) from `{rag_file.name}`.")
            st.rerun()

    with sqlite3.connect(EXT_DB_PATH) as conn:
        doc_rows = conn.execute("SELECT id, doc_name, chunk_text, uploaded_by, uploaded_at FROM rag_documents ORDER BY id DESC").fetchall()

    st.info(f"Indexed Chunks in Store: **{len(doc_rows)}**")

    question = st.text_input("Ask a question about your uploaded college documents", placeholder="e.g., What is the minimum attendance or exam rule?")
    if question.strip() and doc_rows:
        q_tokens = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", question)}
        scored: list[tuple[int, str, str]] = []
        for _, d_name, c_txt, _, _ in doc_rows:
            c_tokens = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", c_txt)}
            overlap_score = len(q_tokens & c_tokens)
            if overlap_score > 0:
                scored.append((overlap_score, d_name, c_txt))
        scored.sort(key=lambda x: x[0], reverse=True)

        st.markdown("### Retrieved Grounded Passages")
        if not scored:
            st.warning("No closely matching keywords found in indexed documents. Try broader terms.")
        else:
            for sc, d_name, c_txt in scored[:3]:
                st.markdown(
                    f"""
                    <div class="ic-card">
                        <span class="gold-text">Source: {d_name}</span> • <small>Relevance score: {sc}</small><br>
                        <p style="margin:6px 0 0 0;">{c_txt}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_marks_and_csv_tab(can_manage: bool) -> None:
    st.subheader("Student Marks CRUD & Bulk CSV Ingestion")
    df = students_to_df(get_students())

    if not can_manage:
        render_student_table_with_bars(df)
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
        target_pct = (
            st.slider("Custom Target (%)", 50.0, 100.0, 75.0, 1.0)
            if target_choice == "Custom"
            else float(target_choice.replace("%", ""))
        )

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
        tier, tip = classify_student_risk(att, agg, readiness)
        render_kpi_cards(
            [
                ("Aggregate %", f"{agg}%"),
                ("Attendance %", f"{att}%"),
                ("AI Readiness", f"{readiness}/100"),
                ("Risk Tier", tier),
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
            f"<span class='gold-text'>Student:</span> {s_name} | <span class='gold-text'>Roll No:</span> `{s_roll}` | "
            f"<span class='gold-text'>Dept:</span> {s_dept} | <span class='gold-text'>Email:</span> {s_email or 'N/A'}<br>"
            f"<small><span class='gold-text'>Mentor Tip:</span> {tip}</small>"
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
    st.divider()
    render_risk_mentor(students_to_df(get_students()), default_roll=roll_input)


def render_timetable_and_assignments(user: dict, can_manage: bool) -> None:
    st.subheader("Departmental Timetable & Assignments Hub")
    t1, t2 = st.tabs(["Timetable", "Assignments & Submissions"])

    with t1:
        f1, f2 = st.columns(2)
        dept_filter = f1.selectbox("Filter Department", ["All", "BCA (AI & DS)", "B.Tech CSE", "MCA"])
        day_filter = f2.selectbox("Filter Day", ["All", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])

        slots = get_timetable_slots(dept_filter, day_filter)
        if slots:
            st.dataframe(
                pd.DataFrame(
                    slots,
                    columns=["ID", "Department", "Day", "Time Slot", "Subject", "Faculty", "Room", "Created By", "Created At"],
                ),
                use_container_width=True,
                hide_index=True,
            )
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
            st.dataframe(
                pd.DataFrame(
                    assignments,
                    columns=["ID", "Title", "Subject", "Department", "Due Date", "Description", "Posted By", "Created At"],
                ),
                use_container_width=True,
                hide_index=True,
            )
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
                st.dataframe(
                    pd.DataFrame(
                        subs,
                        columns=["ID", "Assignment ID", "Username", "Student Name", "Roll No", "Link / Note", "Status", "Submitted At"],
                    ),
                    use_container_width=True,
                    hide_index=True,
                )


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
                <div class="gold-text" style="font-size:1.05rem; margin:4px 0;">{title}</div>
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
            st.dataframe(
                pd.DataFrame(users, columns=["ID", "Full Name", "Username", "Role", "Roll No"]),
                use_container_width=True,
                hide_index=True,
            )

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
    init_extended_db()
    load_css("style.css")

    if "user" not in st.session_state:
        st.session_state["user"] = None

    user = st.session_state["user"]
    if not user:
        render_auth_screen()
        return

    role = user["role"]
    can_manage = role in {"Admin", "Faculty"}
    cohort_df = students_to_df(get_students())

    with st.sidebar:
        st.markdown(f"### {user['full_name']}")
        st.caption(f"Role: **{role}** | Username: `{user['username']}`")
        if role in {"Admin", "Faculty"}:
            nav = st.radio(
                "Navigation",
                [
                    "Analytics & Roster",
                    "AI Risk & What-If Mentor",
                    "Projects & Mentor Chat",
                    "Parent Connect & Dues",
                    "College Docs RAG",
                    "Admissions & Events",
                    "Marks & CSV Hub",
                    "Timetable & Assignments",
                    "Notices & Admin",
                    "Account Settings",
                ],
            )
        else:
            nav = st.radio(
                "Navigation",
                [
                    "My Result & Calculator",
                    "Projects & Mentor Chat",
                    "Parent Connect & Dues",
                    "College Docs RAG",
                    "Admissions & Events",
                    "Timetable & Assignments",
                    "Notices",
                    "Account Settings",
                ],
            )

        st.divider()
        if st.button("Logout", use_container_width=True):
            st.session_state["user"] = None
            st.rerun()

    render_top_bar(user)

    if nav == "Analytics & Roster":
        render_analytics_overview(cohort_df)
    elif nav == "AI Risk & What-If Mentor":
        render_risk_mentor(cohort_df)
    elif nav == "Projects & Mentor Chat":
        render_projects_and_mentor_chat(user, can_manage)
    elif nav == "Parent Connect & Dues":
        render_parent_connect(user, can_manage)
    elif nav == "College Docs RAG":
        render_college_rag(user)
    elif nav == "Admissions & Events":
        render_admissions_and_events(user, can_manage)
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
            <span>IntelliCampus AI • Streamlit + SQLite3</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()