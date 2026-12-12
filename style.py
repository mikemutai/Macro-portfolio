"""
Look and feel for the app: colours, CSS, KPI cards and chart styling.
Change the colours here and the whole app updates.
"""

import streamlit as st

GREEN = "#22C55E"
RED = "#F0524F"
PURPLE = "#7C5CFF"
TEXT = "#E6EAF2"
MUTED = "#8A94A6"
CARD = "#121722"
BORDER = "#1F2735"
GRID = "#1A2230"

CSS = f"""
<style>
#MainMenu, footer {{ visibility: hidden; }}
.block-container {{ padding-top: 2rem; padding-bottom: 3rem; max-width: 1280px; }}

section[data-testid="stSidebar"] {{
    background: #0E131C;
    border-right: 1px solid {BORDER};
}}

div[data-testid="stVerticalBlockBorderWrapper"] {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}

.kpi {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 14px;
    padding: 16px 18px;
    height: 100%;
}}
.kpi-label {{ color: {MUTED}; font-size: 0.85rem; margin-bottom: 6px; }}
.kpi-value {{ font-size: 1.9rem; font-weight: 650; line-height: 1.1; }}
.kpi-sub {{ color: {MUTED}; font-size: 0.8rem; margin-top: 6px; }}

.page-title {{ font-size: 1.7rem; font-weight: 650; margin-bottom: 0.2rem; }}
.page-sub {{ color: {MUTED}; margin-bottom: 1.2rem; }}
.card-title {{ font-weight: 600; font-size: 1rem; margin-bottom: 2px; }}
.demo-banner {{
    background: rgba(124, 92, 255, 0.12);
    border: 1px solid rgba(124, 92, 255, 0.45);
    color: {TEXT};
    padding: 10px 14px;
    border-radius: 10px;
    margin-bottom: 1rem;
    font-size: 0.9rem;
}}
button[kind="primary"], .stButton > button {{ border-radius: 10px; }}

@media (max-width: 640px) {{
    .block-container {{ padding: 1rem 0.8rem 2rem 0.8rem; }}
    .kpi-value {{ font-size: 1.5rem; }}
    .page-title {{ font-size: 1.4rem; }}
}}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str = ""):
    st.markdown(f'<div class="page-title">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="page-sub">{subtitle}</div>', unsafe_allow_html=True)


def card_title(text: str):
    st.markdown(f'<div class="card-title">{text}</div>', unsafe_allow_html=True)


def demo_banner():
    st.markdown(
        '<div class="demo-banner">Demo data is on. These numbers are made up so you '
        "can preview the dashboard. Turn it off in the sidebar to see your own trades.</div>",
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, sub: str = "", tone: str = "neutral"):
    colours = {"good": GREEN, "bad": RED, "accent": PURPLE, "neutral": TEXT}
    st.markdown(
        f'<div class="kpi"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value" style="color:{colours[tone]}">{value}</div>'
        f'<div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def style_fig(fig, height: int = 320):
    """Apply the dark theme to a Plotly chart."""
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=10, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, size=12),
        showlegend=False,
        hoverlabel=dict(bgcolor="#1B2333", font_color=TEXT),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=BORDER)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig
