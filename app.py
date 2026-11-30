import streamlit as st
import pandas as pd

from dashboard_ui import (
    load_custom_css,
    render_hero_header,
    render_kpi_row,
    render_section_heading,
)

try:
    import auth as auth_mod
except Exception:
    auth_mod = None

try:
    import database as db_mod
except Exception:
    db_mod = None

try:
    import model as model_mod
except Exception:
    model_mod = None

try:
    import project as project_mod
except Exception:
    project_mod = None


st.set_page_config(
    page_title="IntelliCampus AI | JECRC University",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_custom_css("style.css")


def init_session_state() -> None:
    defaults = {
        "authenticated": False,
        "user_name": "Antriksh Meena",
        "role": "Student",
        "roll_no": "24bcan0260",
        "attendance_pct": 84.5,
        "cgpa": 8.72,
        "pending_assignments": 2,
        "active_notices": 5,
        "risk_count": 3,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def build_role_kpis(role: str) -> list[dict]:
    role_key = role.lower()
    att = st.session_state["attendance_pct"]
    cgpa = st.session_state["cgpa"]
    pending = st.session_state["pending_assignments"]
    notices = st.session_state["active_notices"]
    risk = st.session_state["risk_count"]

    if role_key == "admin":
        return [
            {"label": "Total Active Students", "value": "1,240", "delta": "BCA AI & DS • 2027 Batch", "tone": "info"},
            {"label": "Avg Campus Attendance", "value": f"{att:.1f}%", "delta": "+2.4% vs last month", "tone": "good"},
            {"label": "Low-Attendance Alerts", "value": str(risk), "delta": "Needs faculty review", "tone": "alert"},
            {"label": "Published Notices", "value": str(notices), "delta": "Timetable & exams active", "tone": "warn"},
        ]
    if role_key == "faculty":
        return [
            {"label": "Assigned Batches", "value": "4", "delta": "Semester IV & VI", "tone": "info"},
            {"label": "Class Attendance Avg", "value": f"{att:.1f}%", "delta": "Above 75% benchmark", "tone": "good"},
            {"label": "Submissions to Grade", "value": str(pending * 7), "delta": "Due within 48 hours", "tone": "warn"},
            {"label": "At-Risk Students", "value": str(risk), "delta": "Early warning flagged", "tone": "alert"},
        ]
    return [
        {
            "label": "Overall Attendance",
            "value": f"{att:.1f}%",
            "delta": "Safe zone (75% min)" if att >= 75 else "Below 75% threshold",
            "tone": "good" if att >= 75 else "alert",
        },
        {"label": "Current CGPA", "value": f"{cgpa:.2f}", "delta": "JECRC University • On Track", "tone": "info"},
        {"label": "Pending Assignments", "value": str(pending), "delta": "Check submission dates", "tone": "warn"},
        {"label": "Active Notices", "value": str(notices), "delta": "Academic & campus updates", "tone": "alert"},
    ]


def render_login_screen() -> None:
    render_hero_header(
        user_name="Guest Session",
        role="Portal Access",
        subtitle="JECRC University • Sign In to IntelliCampus AI",
    )

    left, center, right = st.columns([1, 1.5, 1])
    with center:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Workspace Sign In")
        user_name = st.text_input("Full Name", value=st.session_state["user_name"])
        roll_no = st.text_input("University ID / Roll No", value=st.session_state["roll_no"])
        role = st.selectbox("Select Role", ["Student", "Faculty", "Admin"])

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Enter Dashboard", use_container_width=True):
                st.session_state["authenticated"] = True
                st.session_state["user_name"] = user_name.strip() or "Antriksh Meena"
                st.session_state["roll_no"] = roll_no.strip() or "24bcan0260"
                st.session_state["role"] = role
                st.rerun()
        with col_b:
            if st.button("Quick Student Demo", use_container_width=True):
                st.session_state["authenticated"] = True
                st.session_state["user_name"] = "Antriksh Meena"
                st.session_state["roll_no"] = "24bcan0260"
                st.session_state["role"] = "Student"
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


def render_overview_tab() -> None:
    render_kpi_row(build_role_kpis(st.session_state["role"]))
    st.markdown("")

    main_col, side_col = st.columns([1.85, 1])

    with main_col:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Subject Attendance & Marks Snapshot")
        sample_df = pd.DataFrame(
            {
                "Course": ["Machine Learning", "Data Science", "Web & Cloud", "Database Systems"],
                "Attendance (%)": [88.0, 82.5, 86.0, 81.5],
                "Internal Score": [27, 25, 28, 24],
                "Status": ["Safe", "Safe", "Safe", "Monitor"],
            }
        )
        st.dataframe(sample_df, use_container_width=True, hide_index=True)
        st.bar_chart(sample_df.set_index("Course")["Attendance (%)"])
        st.markdown("</div>", unsafe_allow_html=True)

    with side_col:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Quick Action & Campus Feed")
        st.write(f"**Roll Number:** `{st.session_state['roll_no']}`")
        st.write(f"**Active Role:** `{st.session_state['role']}`")
        st.divider()
        st.write("• Mid-term timetable and lab slots synced.")
        st.write("• CSV attendance & marks export ready.")
        st.write("• AI campus assistant connected.")
        st.markdown("</div>", unsafe_allow_html=True)


def render_ai_assistant_tab() -> None:
    st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
    render_section_heading("IntelliCampus AI Assistant")
    prompt = st.text_area(
        "Ask about attendance criteria, syllabus, timetable, or academic prep",
        placeholder="Example: How many classes do I need to attend to stay above 80%?",
        height=100,
    )
    if st.button("Generate Response"):
        if not prompt.strip():
            st.warning("Please enter a question first.")
        else:
            if model_mod and hasattr(model_mod, "generate_campus_response"):
                reply = model_mod.generate_campus_response(prompt)
            else:
                reply = (
                    "Keep attendance at or above 75% to meet eligibility rules, "
                    "and track weekly lab/assignment milestones early to avoid last-minute backlog."
                )
            st.success(reply)
    st.markdown("</div>", unsafe_allow_html=True)


def render_data_tools_tab() -> None:
    st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
    render_section_heading("CSV Import & Export")
    uploaded = st.file_uploader("Upload CSV (Attendance / Marks / Records)", type=["csv"])
    if uploaded is not None:
        df = pd.read_csv(uploaded)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button(
            label="Download Processed CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="intellicampus_export.csv",
            mime="text/csv",
        )
    else:
        st.info("Upload a CSV file to preview records and export a clean copy.")
    st.markdown("</div>", unsafe_allow_html=True)


def render_main_dashboard() -> None:
    with st.sidebar:
        render_section_heading("Navigation")
        selected_role = st.selectbox(
            "Role View",
            ["Student", "Faculty", "Admin"],
            index=["Student", "Faculty", "Admin"].index(st.session_state["role"]),
        )
        st.session_state["role"] = selected_role

        st.divider()
        if st.button("Logout", use_container_width=True):
            st.session_state["authenticated"] = False
            st.rerun()

    render_hero_header(
        user_name=st.session_state["user_name"],
        role=st.session_state["role"],
    )

    tab1, tab2, tab3 = st.tabs(["Dashboard Overview", "AI Campus Assistant", "CSV & Records"])
    with tab1:
        render_overview_tab()
    with tab2:
        render_ai_assistant_tab()
    with tab3:
        render_data_tools_tab()


def main() -> None:
    init_session_state()
    if not st.session_state["authenticated"]:
        render_login_screen()
    else:
        render_main_dashboard()


if __name__ == "__main__":
    main()