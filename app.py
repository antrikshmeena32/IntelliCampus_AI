from datetime import datetime
import streamlit as st
import pandas as pd

from dashboard_ui import (
    load_custom_css,
    render_hero_header,
    render_kpi_row,
    render_section_heading,
)
from analytics_engine import (
    calculate_attendance_plan,
    score_student_risk,
    detect_timetable_clashes,
    validate_academic_csv,
    answer_campus_query,
)

try:
    import model as model_mod
except Exception:
    model_mod = None


st.set_page_config(
    page_title="IntelliCampus AI | JECRC University",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_custom_css("style.css")


def log_activity(action: str) -> None:
    timestamp = datetime.now().strftime("%H:%M:%S")
    st.session_state["audit_log"].insert(
        0,
        {
            "Time": timestamp,
            "User": st.session_state.get("user_name", "System"),
            "Role": st.session_state.get("role", "Student"),
            "Action": action,
        },
    )


def init_session_state() -> None:
    defaults = {
        "authenticated": False,
        "user_name": "Antriksh Meena",
        "role": "Student",
        "roll_no": "24bcan0260",
        "attended_classes": 68,
        "total_classes": 80,
        "cgpa": 8.72,
        "pending_assignments": 2,
        "active_notices": 5,
        "chat_history": [],
        "audit_log": [
            {"Time": "09:00:00", "User": "System", "Role": "Core", "Action": "IntelliCampus AI Engine Initialized"}
        ],
        "timetable_df": pd.DataFrame(
            [
                {"Day": "Monday", "Slot": "09:30 - 10:30", "Course": "Machine Learning", "Room": "Lab-302", "Faculty": "Dr. Sharma", "Batch": "BCA-AI-A"},
                {"Day": "Monday", "Slot": "10:30 - 11:30", "Course": "Data Science", "Room": "CR-104", "Faculty": "Prof. Verma", "Batch": "BCA-AI-A"},
                {"Day": "Tuesday", "Slot": "09:30 - 10:30", "Course": "Cloud & Web", "Room": "Lab-305", "Faculty": "Prof. Nair", "Batch": "BCA-AI-A"},
                {"Day": "Wednesday", "Slot": "11:30 - 12:30", "Course": "Database Systems", "Room": "CR-201", "Faculty": "Dr. Mehta", "Batch": "BCA-AI-A"},
            ]
        ),
        "courses_df": pd.DataFrame(
            [
                {"Course": "Machine Learning", "Attended": 18, "Total": 20, "Internal (30)": 27},
                {"Course": "Data Science", "Attended": 16, "Total": 20, "Internal (30)": 25},
                {"Course": "Cloud & Web", "Attended": 17, "Total": 20, "Internal (30)": 28},
                {"Course": "Database Systems", "Attended": 17, "Total": 20, "Internal (30)": 24},
            ]
        ),
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def build_role_kpis(role: str) -> list[dict]:
    role_key = role.lower()
    plan = calculate_attendance_plan(
        st.session_state["attended_classes"],
        st.session_state["total_classes"],
        75.0,
    )
    att = plan["current_pct"]
    cgpa = st.session_state["cgpa"]
    pending = st.session_state["pending_assignments"]
    notices = st.session_state["active_notices"]

    if role_key == "admin":
        clashes = len(detect_timetable_clashes(st.session_state["timetable_df"]))
        return [
            {"label": "Active Cohort", "value": "BCA AI & DS", "delta": "JECRC University • 2027", "tone": "info"},
            {"label": "Avg Attendance", "value": f"{att:.1f}%", "delta": plan["status"], "tone": plan["tone"]},
            {"label": "Timetable Clashes", "value": str(clashes), "delta": "Auto-detected across rooms", "tone": "good" if clashes == 0 else "alert"},
            {"label": "Audit Events", "value": str(len(st.session_state["audit_log"])), "delta": "Live session tracking", "tone": "warn"},
        ]

    if role_key == "faculty":
        return [
            {"label": "Assigned Courses", "value": str(len(st.session_state["courses_df"])), "delta": "Semester IV Active", "tone": "info"},
            {"label": "Class Attendance", "value": f"{att:.1f}%", "delta": plan["status"], "tone": plan["tone"]},
            {"label": "Pending Reviews", "value": str(pending * 6), "delta": "Lab & assignment queue", "tone": "warn"},
            {"label": "Active Notices", "value": str(notices), "delta": "Published to students", "tone": "good"},
        ]

    return [
        {"label": "Overall Attendance", "value": f"{att:.1f}%", "delta": plan["summary"][:36], "tone": plan["tone"]},
        {"label": "Current CGPA", "value": f"{cgpa:.2f}", "delta": "JECRC University • On Track", "tone": "info"},
        {"label": "Safe Bunks Left", "value": str(plan["safe_bunks"]), "delta": "At 75% eligibility rule", "tone": "good" if plan["safe_bunks"] > 0 else "alert"},
        {"label": "Pending Tasks", "value": str(pending), "delta": f"{notices} active campus notices", "tone": "warn"},
    ]


def render_login_screen() -> None:
    render_hero_header(
        user_name="Guest Session",
        role="Portal Access",
        subtitle="JECRC University • Sign In to IntelliCampus AI",
    )

    _, center, _ = st.columns([1, 1.5, 1])
    with center:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Workspace Sign In")
        user_name = st.text_input("Full Name", value=st.session_state["user_name"])
        roll_no = st.text_input("University Roll No / ID", value=st.session_state["roll_no"])
        role = st.selectbox("Select Role", ["Student", "Faculty", "Admin"])

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Enter Dashboard", use_container_width=True):
                st.session_state["authenticated"] = True
                st.session_state["user_name"] = user_name.strip() or "Antriksh Meena"
                st.session_state["roll_no"] = roll_no.strip() or "24bcan0260"
                st.session_state["role"] = role
                log_activity(f"Signed in as {role}")
                st.rerun()
        with col_b:
            if st.button("Quick Student Demo", use_container_width=True):
                st.session_state["authenticated"] = True
                st.session_state["user_name"] = "Antriksh Meena"
                st.session_state["roll_no"] = "24bcan0260"
                st.session_state["role"] = "Student"
                log_activity("Started Quick Student Demo")
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


def render_overview_tab() -> None:
    render_kpi_row(build_role_kpis(st.session_state["role"]))
    st.markdown("")

    main_col, side_col = st.columns([1.85, 1])

    with main_col:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Subject Performance & Early Risk Matrix")
        df = st.session_state["courses_df"].copy()
        df["Attendance (%)"] = ((df["Attended"] / df["Total"]) * 100).round(1)
        risk_info = [
            score_student_risk(row["Attendance (%)"], row["Internal (30)"])
            for _, row in df.iterrows()
        ]
        df["Risk Level"] = [r["risk_level"] for r in risk_info]
        df["Risk Score"] = [r["risk_score"] for r in risk_info]

        st.dataframe(df, use_container_width=True, hide_index=True)
        st.bar_chart(df.set_index("Course")[["Attendance (%)", "Internal (30)"]])
        st.markdown("</div>", unsafe_allow_html=True)

    with side_col:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Interactive Attendance Simulator")
        total_cls = st.slider("Total Classes Conducted", 10, 200, int(st.session_state["total_classes"]))
        attended_cls = st.slider("Classes Attended", 0, total_cls, min(int(st.session_state["attended_classes"]), total_cls))
        target_pct = st.slider("Target Threshold (%)", 65, 95, 75)

        st.session_state["total_classes"] = total_cls
        st.session_state["attended_classes"] = attended_cls

        plan = calculate_attendance_plan(attended_cls, total_cls, float(target_pct))
        st.metric("Simulated Attendance", f"{plan['current_pct']}%", plan["status"])
        if plan["tone"] == "alert":
            st.error(plan["summary"])
        elif plan["tone"] == "warn":
            st.warning(plan["summary"])
        else:
            st.success(plan["summary"])
        st.markdown("</div>", unsafe_allow_html=True)


def render_timetable_tab() -> None:
    st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
    render_section_heading("Smart Timetable & Clash Detector")

    with st.form("add_slot_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        day = c1.selectbox("Day", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
        slot = c2.selectbox("Time Slot", ["09:30 - 10:30", "10:30 - 11:30", "11:30 - 12:30", "01:30 - 02:30", "02:30 - 03:30"])
        course = c3.text_input("Course Name", placeholder="Deep Learning")

        c4, c5, c6 = st.columns(3)
        room = c4.text_input("Room / Lab", placeholder="Lab-302")
        faculty = c5.text_input("Faculty", placeholder="Dr. Sharma")
        batch = c6.text_input("Batch", value="BCA-AI-A")

        if st.form_submit_button("Add Slot & Run Clash Check"):
            if course.strip() and room.strip() and faculty.strip():
                new_row = pd.DataFrame(
                    [{"Day": day, "Slot": slot, "Course": course.strip(), "Room": room.strip(), "Faculty": faculty.strip(), "Batch": batch.strip()}]
                )
                st.session_state["timetable_df"] = pd.concat([st.session_state["timetable_df"], new_row], ignore_index=True)
                log_activity(f"Added timetable slot: {course.strip()} ({day} {slot})")
                st.rerun()
            else:
                st.warning("Fill Course, Room, and Faculty before adding a slot.")

    clashes_df = detect_timetable_clashes(st.session_state["timetable_df"])
    if not clashes_df.empty:
        st.error(f"{len(clashes_df)} Timetable Clash(es) Detected!")
        st.dataframe(clashes_df, use_container_width=True, hide_index=True)
    else:
        st.success("Zero room, faculty, or batch clashes detected in the current schedule.")

    st.dataframe(st.session_state["timetable_df"], use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)


def render_ai_assistant_tab() -> None:
    st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
    render_section_heading("IntelliCampus AI Campus Assistant")

    q_col1, q_col2, q_col3 = st.columns(3)
    quick_prompt = ""
    if q_col1.button("Check 75% Attendance Status", use_container_width=True):
        quick_prompt = "How is my 75% attendance status and safe bunks?"
    if q_col2.button("Check CGPA & Exam Strategy", use_container_width=True):
        quick_prompt = "How can I maintain a strong CGPA in internal exams?"
    if q_col3.button("Search Campus Info Rules", use_container_width=True):
        quick_prompt = "Show campus guidelines and academic rules"

    user_prompt = st.text_input(
        "Ask anything about attendance, marks, timetable, or campus-info",
        value=quick_prompt,
        placeholder="Type your question...",
    )

    if st.button("Ask IntelliCampus AI"):
        if user_prompt.strip():
            context = {
                "attended_classes": st.session_state["attended_classes"],
                "total_classes": st.session_state["total_classes"],
                "cgpa": st.session_state["cgpa"],
            }
            reply = answer_campus_query(user_prompt, context, model_mod)
            st.session_state["chat_history"].append(("You", user_prompt))
            st.session_state["chat_history"].append(("IntelliCampus AI", reply))
            log_activity("Queried IntelliCampus AI Assistant")

    for speaker, msg in reversed(st.session_state["chat_history"][-6:]):
        if speaker == "You":
            st.info(f"**You:** {msg}")
        else:
            st.success(f"**IntelliCampus AI:** {msg}")

    st.markdown("</div>", unsafe_allow_html=True)


def render_data_audit_tab() -> None:
    st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
    render_section_heading("Schema-Validated CSV Import & Risk Scoring")

    sample_template = pd.DataFrame(
        [
            {"Roll_No": "24bcan0260", "Student_Name": "Antriksh Meena", "Course": "Machine Learning", "Attended": 24, "Total_Classes": 28, "Internal_Marks": 27},
            {"Roll_No": "24bcan0261", "Student_Name": "Rohan Sharma", "Course": "Machine Learning", "Attended": 18, "Total_Classes": 28, "Internal_Marks": 14},
        ]
    )
    st.download_button(
        "Download Sample CSV Template",
        data=sample_template.to_csv(index=False).encode("utf-8"),
        file_name="intellicampus_template.csv",
        mime="text/csv",
    )

    uploaded = st.file_uploader("Upload Student Records CSV", type=["csv"])
    if uploaded is not None:
        raw_df = pd.read_csv(uploaded)
        clean_df, err_df = validate_academic_csv(raw_df)
        log_activity(f"Validated CSV upload ({len(clean_df)} valid, {len(err_df)} flagged)")

        if not err_df.empty:
            st.warning(f"{len(err_df)} row(s) failed validation:")
            st.dataframe(err_df, use_container_width=True, hide_index=True)

        if not clean_df.empty:
            st.success(f"{len(clean_df)} valid record(s) processed with AI risk scores:")
            st.dataframe(clean_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Export Scored CSV Report",
                data=clean_df.to_csv(index=False).encode("utf-8"),
                file_name="intellicampus_scored_report.csv",
                mime="text/csv",
            )
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
    render_section_heading("Live Session Audit Log")
    st.dataframe(pd.DataFrame(st.session_state["audit_log"]), use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)


def render_main_dashboard() -> None:
    with st.sidebar:
        render_section_heading("Command Controls")
        selected_role = st.selectbox(
            "Switch Role View",
            ["Student", "Faculty", "Admin"],
            index=["Student", "Faculty", "Admin"].index(st.session_state["role"]),
        )
        if selected_role != st.session_state["role"]:
            st.session_state["role"] = selected_role
            log_activity(f"Switched role view to {selected_role}")
            st.rerun()

        st.divider()
        st.caption(f"ID: {st.session_state['roll_no']}")
        if st.button("Logout", use_container_width=True):
            log_activity("Signed out")
            st.session_state["authenticated"] = False
            st.rerun()

    render_hero_header(
        user_name=st.session_state["user_name"],
        role=st.session_state["role"],
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "Command Overview",
            "Smart Timetable",
            "AI Campus Assistant",
            "CSV Validator & Audit",
        ]
    )
    with tab1:
        render_overview_tab()
    with tab2:
        render_timetable_tab()
    with tab3:
        render_ai_assistant_tab()
    with tab4:
        render_data_audit_tab()


def main() -> None:
    init_session_state()
    if not st.session_state["authenticated"]:
        render_login_screen()
    else:
        render_main_dashboard()


if __name__ == "__main__":
    main()