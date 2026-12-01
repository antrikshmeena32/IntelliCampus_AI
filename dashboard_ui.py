import base64
from pathlib import Path
import streamlit as st


JECRC_IMAGE_URL = "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcS67XBY6Bv44ZC-AsuurG8c5lzTldf2jXR2BCGislwppA&s=10"

JECRC_CONTACT = {
    "university": "JECRC University, Jaipur",
    "address": "Plot No. IS-2036 to IS-2039, Ramchandrapura Industrial Area, Sitapura, Vidhani, Jaipur, Rajasthan 303905",
    "phone": "+91-141-2770232",
    "email": "info@jecrcu.edu.in",
    "website": "https://jecrcuniversity.edu.in",
}


def load_custom_css(css_path: str = "style.css") -> None:
    path = Path(css_path)
    if path.exists():
        st.markdown(f"<style>{path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _resolve_image_src(url_value: str, local_candidates: list[str]) -> str:
    if url_value and url_value.strip():
        return url_value.strip()
    for candidate in local_candidates:
        path = Path(candidate)
        if path.exists() and path.is_file():
            ext = path.suffix.lower().lstrip(".") or "png"
            encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
            return f"data:image/{ext};base64,{encoded}"
    return ""


def render_hero_header(
    user_name: str,
    role: str,
    subtitle: str = "JECRC University • AI-Powered Academic & Campus Command Center",
    logo_url: str = JECRC_IMAGE_URL,
    banner_url: str = JECRC_IMAGE_URL,
    contact: dict | None = None,
) -> None:
    info = contact or JECRC_CONTACT
    logo_src = _resolve_image_src(
        logo_url,
        ["assets/jecrc_logo.png", "assets/logo.png", "assets/jecrc.jpg", "assets/logo.jpg"],
    )
    banner_src = _resolve_image_src(
        banner_url,
        ["assets/jecrc_banner.jpg", "assets/jecrc_campus.jpg", "assets/banner.png"],
    )

    if logo_src:
        logo_html = f'<img src="{logo_src}" class="ic-logo-img" alt="JECRC Logo" />'
    else:
        logo_html = '<div class="ic-logo-fallback">JU</div>'

    bg_html = f'<div class="ic-hero-bg" style="background-image:url(\'{banner_src}\');"></div>' if banner_src else ""

    st.markdown(
        f"""
        <div class="ic-hero-card">
            {bg_html}
            <div class="ic-hero-inner">
                <div class="ic-brand-left">
                    {logo_html}
                    <div>
                        <h1 class="ic-title">IntelliCampus AI</h1>
                        <p class="ic-subtitle">{subtitle}</p>
                    </div>
                </div>
                <div class="ic-pill-group">
                    <span class="ic-pill ic-pill-live">● SYSTEM ONLINE</span>
                    <span class="ic-pill ic-pill-role">{role.upper()}</span>
                    <span class="ic-pill">{user_name}</span>
                </div>
            </div>
            <div class="ic-contact-strip">
                <span>🏛️ {info.get("university", "")}</span>
                <span>📞 {info.get("phone", "")}</span>
                <span>✉️ {info.get("email", "")}</span>
                <span>🌐 {info.get("website", "")}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(metrics: list[dict]) -> None:
    cols = st.columns(len(metrics))
    for col, item in zip(cols, metrics):
        tone = item.get("tone", "info")
        with col:
            st.markdown(
                f"""
                <div class="ic-kpi-card">
                    <div class="ic-kpi-label">{item.get("label", "")}</div>
                    <div class="ic-kpi-value">{item.get("value", "-")}</div>
                    <div class="ic-kpi-delta delta-{tone}">{item.get("delta", "")}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_section_heading(title: str) -> None:
    st.markdown(f'<div class="ic-section-head">{title}</div>', unsafe_allow_html=True)


def render_contact_footer(contact: dict | None = None) -> None:
    info = contact or JECRC_CONTACT
    st.markdown(
        f"""
        <div class="ic-footer">
            <span><strong>{info.get("university", "")}</strong> — {info.get("address", "")}</span>
            <span>Helpdesk: {info.get("phone", "")} | {info.get("email", "")}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )