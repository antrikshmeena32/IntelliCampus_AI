import base64
from pathlib import Path
import streamlit as st


def load_custom_css(css_path: str = "style.css") -> None:
    path = Path(css_path)
    if path.exists():
        st.markdown(f"<style>{path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _encode_logo(logo_path: str) -> str:
    path = Path(logo_path)
    if not path.exists():
        return ""
    ext = path.suffix.lower().lstrip(".") or "png"
    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    return f"data:image/{ext};base64,{encoded}"


def render_hero_header(
    user_name: str,
    role: str,
    subtitle: str = "JECRC University • AI-Powered Academic & Campus Command Center",
    logo_path: str = "assets/logo.png",
) -> None:
    logo_uri = _encode_logo(logo_path)
    if logo_uri:
        logo_html = f'<img src="{logo_uri}" style="width:46px;height:46px;border-radius:12px;object-fit:cover;border:1px solid rgba(255,255,255,0.18);" />'
    else:
        logo_html = '<div class="ic-logo-badge">IC</div>'

    st.markdown(
        f"""
        <div class="ic-hero-bar">
            <div class="ic-brand-wrap">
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