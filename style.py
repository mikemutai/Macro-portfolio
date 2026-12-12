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



EXTRA_CSS = """
<style>
/* ---------- Sidebar brand ---------- */
.brand { display:flex; align-items:center; gap:12px; padding:6px 4px 18px 4px; }
.brand-logo { font-size:1.5rem; background:rgba(124,92,255,0.16); border-radius:12px;
              width:42px; height:42px; display:flex; align-items:center; justify-content:center; }
.brand-name { font-weight:650; font-size:1.05rem; line-height:1.2; }
.brand-tag { color:%MUTED%; font-size:0.78rem; }

/* ---------- Sidebar navigation (radio styled as menu items) ---------- */
section[data-testid="stSidebar"] div[role="radiogroup"] { gap:4px; }
section[data-testid="stSidebar"] div[role="radiogroup"] > label {
    width:100%; padding:9px 12px; border-radius:10px; cursor:pointer;
    transition: background 0.15s ease;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover { background:rgba(124,92,255,0.10); }
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
    background:rgba(124,92,255,0.20); box-shadow: inset 3px 0 0 %PURPLE%;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child { display:none; }
section[data-testid="stSidebar"] div[role="radiogroup"] > label p { font-size:0.95rem; }

/* toggle: remove the odd highlighted box behind its label */
div[data-testid="stToggle"] label, div[data-testid="stCheckbox"] label { background:transparent !important; }

/* ---------- Sidebar status ---------- */
.side-status { font-size:0.82rem; color:%MUTED%; line-height:1.7; padding:4px 2px; }
.side-status .dot { display:inline-block; width:8px; height:8px; border-radius:50%;
                    margin-right:8px; background:%MUTED%; }
.side-status .dot.on { background:%GREEN%; }

/* ---------- Get started checklist ---------- */
.progress-wrap { height:8px; background:%BORDER%; border-radius:999px; overflow:hidden; margin:10px 0 6px 0; }
.progress-bar { height:100%; background:%PURPLE%; border-radius:999px; }
.progress-text { color:%MUTED%; font-size:0.82rem; margin-bottom:14px; }
.step { display:flex; gap:14px; align-items:flex-start; padding:12px 14px; border-radius:12px;
        border:1px solid transparent; margin-bottom:6px; }
.step-mark { flex:0 0 28px; height:28px; border-radius:50%; display:flex; align-items:center;
             justify-content:center; font-size:0.82rem; font-weight:650;
             border:1.5px solid %BORDER%; color:%MUTED%; }
.step-label { font-weight:600; }
.step-hint { color:%MUTED%; font-size:0.85rem; margin-top:2px; }
.step.done .step-mark { background:%GREEN%; border-color:%GREEN%; color:#0B0E14; }
.step.done .step-label { color:%MUTED%; text-decoration:line-through; }
.step.next { background:rgba(124,92,255,0.10); border-color:rgba(124,92,255,0.45); }
.step.next .step-mark { border-color:%PURPLE%; color:%PURPLE%; }
</style>
"""


def inject_css():
    extra = EXTRA_CSS
    for token, value in [("%MUTED%", MUTED), ("%PURPLE%", PURPLE), ("%GREEN%", GREEN), ("%BORDER%", BORDER)]:
        extra = extra.replace(token, value)
    st.markdown(CSS + extra, unsafe_allow_html=True)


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


def sidebar_brand():
    st.sidebar.markdown(
        '<div class="brand"><div class="brand-logo">📈</div><div>'
        '<div class="brand-name">Macro Journal</div>'
        '<div class="brand-tag">Trade journal and macro screen</div></div></div>',
        unsafe_allow_html=True,
    )


def sidebar_status(role: str, storage_name: str, active: bool):
    dot = "dot on" if active else "dot"
    st.sidebar.markdown(
        f'<div class="side-status"><span class="{dot}"></span>{role}<br>'
        f'<span class="dot on"></span>Data stored in {storage_name}</div>',
        unsafe_allow_html=True,
    )


def checklist_html(steps) -> str:
    """steps: list of (label, hint, done). Highlights the first unfinished step."""
    done_n = sum(1 for _, _, d in steps if d)
    pct = int(done_n / len(steps) * 100)
    next_idx = next((i for i, (_, _, d) in enumerate(steps) if not d), None)
    rows = ""
    for i, (label, hint, done) in enumerate(steps):
        cls = "step done" if done else ("step next" if i == next_idx else "step")
        mark = "✓" if done else str(i + 1)
        rows += (f'<div class="{cls}"><div class="step-mark">{mark}</div>'
                 f'<div><div class="step-label">{label}</div>'
                 f'<div class="step-hint">{hint}</div></div></div>')
    return (f'<div class="progress-wrap"><div class="progress-bar" style="width:{pct}%"></div></div>'
            f'<div class="progress-text">{done_n} of {len(steps)} steps done</div>{rows}')
