import math
import streamlit as st
import pandas as pd

from dashboard_ui import (
    JECRC_CONTACT,
    load_custom_css,
    render_hero_header,
    render_kpi_row,
    render_section_heading,
    render_contact_footer,
)


st.set_page_config(
    page_title="IntelliCampus AI | JECRC University",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_custom_css("style.css")


def init_state() -> None:
    defaults = {
        "authenticated": True,
        "user_name": "Antriksh Meena",
        "roll_no": "24bcan0260",
        "role": "Student",
        "jecrc_logo_url": "",
        "jecrc_banner_url": "",
        "contact_phone": JECRC_CONTACT["phone"],
        "contact_email": JECRC_CONTACT["email"],
        "contact_address": JECRC_CONTACT["address"],
        "courses_df": pd.DataFrame(
            [
                {"Course": "Machine Learning", "Attended": 24, "Total": 28, "Internal (30)": 27},
                {"Course": "Data Science", "Attended": 22, "Total": 28, "Internal (30)": 25},
                {"Course": "Cloud & Web Tech", "Attended": 25, "Total": 28, "Internal (30)": 28},
                {"Course": "Database Systems", "Attended": 21, "Total": 28, "Internal (30)": 24},
            ]
        ),
        "notices": [
            {"Date": "01 Dec 2026", "Title": "End-Semester Practical Exam Schedule Released", "Category": "Exam"},
            {"Date": "28 Nov 2026", "Title": "Minimum 75% Attendance Verification Notice", "Category": "Academic"},
            {"Date": "25 Nov 2026", "Title": "AI & Data Science Project Showcase Registration", "Category": "Department"},
        ],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def compute_attendance_summary(attended: int, total: int, target: float = 75.0) -> dict:
    if total <= 0:
        return {"pct": 0.0, "status": "No Classes", "tone": "warn", "note": "Add classes to calculate"}
    pct = (attended / total) * 100.0
    ratio = target / 100.0
    if pct < target:
        needed = max(0, math.ceil((ratio * total - attended) / (1.0 - ratio)))
        return {
            "pct": round(pct, 1),
            "status": "Below 75%",
            "tone": "alert",
            "note": f"Attend next {needed} classes to reach {target:.0f}%",
        }
    safe_bunks = max(0, math.floor((attended / ratio) - total))
    return {
        "pct": round(pct, 1),
        "status": "Safe Zone",
        "tone": "good" if pct >= 80 else "warn",
        "note": f"{safe_bunks} safe leaves available above {target:.0f}%",
    }


def render_sidebar() -> dict:
    with st.sidebar:
        render_section_heading("Portal Controls")
        st.session_state["role"] = st.selectbox(
            "Active Role",
            ["Student", "Faculty", "Admin"],
            index=["Student", "Faculty", "Admin"].index(st.session_state["role"]),
        )
        st.session_state["user_name"] = st.text_input("Display Name", value=st.session_state["user_name"])
        st.session_state["roll_no"] = st.text_input("University ID / Roll No", value=st.session_state["roll_no"])

        st.divider()
        render_section_heading("JECRC Branding & Contact")
        st.session_state["jecrc_logo_url"] = st.text_input(
            "JECRC Logo Image URL",
            value=st.session_state["jecrc_logo_url"],
            placeholder="Paste JECRC logo image link here...",
        )
        st.session_state["jecrc_banner_url"] = st.text_input(
            "JECRC Campus Banner URL",
            value=st.session_state["jecrc_banner_url"],
            placeholder="Paste JECRC campus image link here...",
        )
        st.session_state["contact_phone"] = st.text_input("Campus Phone", value=st.session_state["contact_phone"])
        st.session_state["contact_email"] = st.text_input("Campus Email", value=st.session_state["contact_email"])
        st.session_state["contact_address"] = st.text_area("Campus Address", value=st.session_state["contact_address"], height=75)

    return {
        "university": JECRC_CONTACT["university"],
        "address": st.session_state["contact_address"],
        "phone": st.session_state["contact_phone"],
        "email": st.session_state["contact_email"],
        "website": JECRC_CONTACT["website"],
    }


def render_dashboard_tab() -> None:
    df = st.session_state["courses_df"].copy()
    total_attended = int(df["Attended"].sum())
    total_classes = int(df["Total"].sum())
    att_info = compute_attendance_summary(total_attended, total_classes, 75.0)
    avg_internal = round(float(df["Internal (30)"].mean()), 1)
    est_cgpa = round(min(10.0, (avg_internal / 30.0) * 10.0), 2)

    render_kpi_row(
        [
            {"label": "Overall Attendance", "value": f"{att_info['pct']}%", "delta": att_info["note"], "tone": att_info["tone"]},
            {"label": "Estimated CGPA", "value": f"{est_cgpa:.2f}", "delta": f"Avg Internal: {avg_internal}/30", "tone": "info"},
            {"label": "Enrolled Subjects", "value": str(len(df)), "delta": f"ID: {st.session_state['roll_no']}", "tone": "good"},
            {"label": "Active Notices", "value": str(len(st.session_state["notices"])), "delta": "JECRC Academic Feed", "tone": "warn"},
        ]
    )
    st.markdown("")

    left_col, right_col = st.columns([1.8, 1])

    with left_col:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Interactive Subject Attendance & Internal Marks")
        edited_df = st.data_editor(
            df,
            use_container_width=True,
            hide_index=True,
            num_rows="dynamic",
            key="course_editor",
        )
        st.session_state["courses_df"] = edited_df

        chart_df = edited_df.copy()
        chart_df["Attendance (%)"] = ((chart_df["Attended"] / chart_df["Total"].replace(0, 1)) * 100).round(1)
        st.bar_chart(chart_df.set_index("Course")[["Attendance (%)", "Internal (30)"]])
        st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Live Attendance Simulator")
        sim_total = st.slider("Total Classes", 10, 200, max(10, total_classes))
        sim_att = st.slider("Attended Classes", 0, sim_total, min(total_attended, sim_total))
        sim_target = st.slider("Target Criteria (%)", 65, 90, 75)
        sim_result = compute_attendance_summary(sim_att, sim_total, float(sim_target))

        st.metric("Projected Attendance", f"{sim_result['pct']}%", sim_result["status"])
        if sim_result["tone"] == "alert":
            st.error(sim_result["note"])
        elif sim_result["tone"] == "warn":
            st.warning(sim_result["note"])
        else:
            st.success(sim_result["note"])
        st.markdown("</div>", unsafe_allow_html=True)


def render_notices_and_contact_tab(contact_info: dict) -> None:
    col1, col2 = st.columns([1.4, 1])

    with col1:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("Campus Notices & Circulars")
        st.dataframe(pd.DataFrame(st.session_state["notices"]), use_container_width=True, hide_index=True)

        with st.form("new_notice_form", clear_on_submit=True):
            n_title = st.text_input("Publish New Notice")
            n_cat = st.selectbox("Category", ["Academic", "Exam", "Department", "Event"])
            if st.form_submit_button("Post Notice"):
                if n_title.strip():
                    st.session_state["notices"].insert(
                        0,
                        {"Date": "Today", "Title": n_title.strip(), "Category": n_cat},
                    )
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="ic-panel">', unsafe_allow_html=True)
        render_section_heading("JECRC University Contact Directory")
        st.write(f"**Institution:** {contact_info['university']}")
        st.write(f"**Campus Address:** {contact_info['address']}")
        st.write(f"**Admission & Helpdesk:** {contact_info['phone']}")
        st.write(f"**Official Email:** {contact_info['email']}")
        st.write(f"**Website:** {contact_info['website']}")
        st.markdown("</div>", unsafe_allow_html=True)


def main() -> None:
    init_state()
    contact_info = render_sidebar()

    render_hero_header(
        user_name=st.session_state["user_name"],
        role=st.session_state["role"],
        logo_url=st.session_state["jecrc_logo_url"],
        banner_url=st.session_state["jecrc_banner_url"],
        contact=contact_info,
    )

    tab1, tab2 = st.tabs(["Interactive Dashboard", "Notices & JECRC Contact"])
    with tab1:
        render_dashboard_tab()
    with tab2:
        render_notices_and_contact_tab(contact_info)

    render_contact_footer(contact_info)


if __name__ == "__main__":
    main()