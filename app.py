"""
Macro Journal - a Streamlit app to run a daily macro screen, write
trade memos, and review a trade log on a dashboard.

Run it with:  streamlit run app.py
Everything is saved as plain files (memos/*.md and data/*.csv) so it
can be committed to GitHub.
"""

import calendar
import io
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

import storage
import style

BASE = Path(__file__).parent
store = storage.get_store(str(BASE))
TRADE_COLUMNS = storage.TRADE_COLUMNS

st.set_page_config(page_title="Macro Journal", page_icon="📈", layout="wide")
style.inject_css()


# ---------------------------------------------------------------
# Market data
# ---------------------------------------------------------------
@st.cache_data(ttl=3600)
def load_fred(series_id: str, start: str) -> pd.Series:
    """Download one data series from FRED (no API key needed)."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    text = requests.get(url, timeout=20).text
    df = pd.read_csv(io.StringIO(text))
    dates = pd.to_datetime(df.iloc[:, 0])
    values = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    series = pd.Series(values.values, index=dates, name=series_id).dropna()
    return series[series.index >= pd.to_datetime(start)]


@st.cache_data(ttl=3600)
def load_yahoo(ticker: str, start: str) -> pd.Series:
    """Download a price series from Yahoo Finance (gold futures, DXY)."""
    import yfinance as yf

    df = yf.download(ticker, start=start, progress=False, auto_adjust=True)
    close = df["Close"]
    if isinstance(close, pd.DataFrame):  # newer yfinance returns a DataFrame
        close = close.iloc[:, 0]
    close.name = ticker
    return close.dropna()


# name -> (source, code)
SCREEN = {
    "10Y TIPS real yield (%)": ("fred", "DFII10"),
    "2Y Treasury yield (%)": ("fred", "DGS2"),
    "10Y Treasury yield (%)": ("fred", "DGS10"),
    "S&P 500": ("fred", "SP500"),
    "Gold futures (GC=F)": ("yahoo", "GC=F"),
    "US Dollar Index (DXY)": ("yahoo", "DX-Y.NYB"),
}


def get_series(name: str, start: str):
    source, code = SCREEN[name]
    try:
        return load_fred(code, start) if source == "fred" else load_yahoo(code, start)
    except Exception as err:  # keep the app alive if the internet/source fails
        st.warning(f"Could not load {name}: {err}")
        return None


# ---------------------------------------------------------------
# Trade data and statistics
# ---------------------------------------------------------------
def read_trades() -> pd.DataFrame:
    return store.read_trades()


def demo_trades() -> pd.DataFrame:
    """Made-up trades so the dashboard can be previewed. Never saved."""
    rng = np.random.default_rng(7)
    days = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=90)
    picks = sorted(rng.choice(len(days), size=38, replace=False))
    rows = []
    for i in picks:
        r = float(rng.choice([-1.0, -1.0, -0.5, 0.4, 1.2, 1.8, 2.5, 3.0]))
        rows.append({
            "date": days[i],
            "instrument": rng.choice(["XAU/USD", "EUR/USD", "US500", "NAS100"]),
            "direction": rng.choice(["Long", "Short"]),
            "entry": 0.0, "stop": 0.0, "exit": 0.0,
            "risk_pct": 0.5, "r_multiple": r, "result_pct": r * 0.5,
            "memo": "demo-memo.md" if rng.random() < 0.6 else "", "notes": "demo",
        })
    return pd.DataFrame(rows, columns=TRADE_COLUMNS)


def calc_r_multiple(entry: float, stop: float, exit_price: float) -> float:
    """R = profit divided by the amount risked. Works for longs and shorts."""
    risk = entry - stop
    if risk == 0:
        return 0.0
    return (exit_price - entry) / risk


def trade_stats(trades: pd.DataFrame) -> dict:
    """Core performance numbers, with returns compounded trade by trade."""
    if trades.empty:
        return {}
    t = trades.sort_values("date").reset_index(drop=True)
    res = t["result_pct"].astype(float)
    equity = 100 * (1 + res / 100).cumprod()
    peak = np.maximum.accumulate(np.concatenate([[100.0], equity.values]))[1:]
    drawdown = (equity.values / peak - 1) * 100

    wins, losses = res[res > 0], res[res < 0]
    gross_loss = abs(losses.sum())
    return {
        "trades": len(t),
        "wins": int((res > 0).sum()),
        "losses": int((res < 0).sum()),
        "flat": int((res == 0).sum()),
        "win_rate": (res > 0).mean() * 100,
        "avg_r": t["r_multiple"].astype(float).mean(),
        "total_return": equity.iloc[-1] - 100,
        "max_drawdown": float(drawdown.min()),
        "profit_factor": (wins.sum() / gross_loss) if gross_loss > 0 else None,
        "avg_win": wins.mean() if len(wins) else 0.0,
        "avg_loss": losses.mean() if len(losses) else 0.0,
        "dates": t["date"],
        "equity": equity,
        "drawdown": pd.Series(drawdown),
        "trades_df": t,
    }


def get_trades() -> pd.DataFrame:
    if st.session_state.get("demo", False):
        return demo_trades()
    return read_trades()


def filter_trades(df: pd.DataFrame, period: str, instruments: list) -> pd.DataFrame:
    if period != "All time":
        days = {"30 days": 30, "90 days": 90, "1 year": 365}[period]
        cutoff = pd.Timestamp.today().normalize() - pd.Timedelta(days=days)
        df = df[df["date"] >= cutoff]
    if instruments:
        df = df[df["instrument"].isin(instruments)]
    return df


# ---------------------------------------------------------------
# Charts
# ---------------------------------------------------------------
def equity_chart(stats: dict):
    start = stats["dates"].iloc[0] - pd.Timedelta(days=1)
    x = [start] + list(stats["dates"])
    y = [100.0] + list(stats["equity"])
    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="lines", line=dict(color=style.PURPLE, width=2.5),
        fill="tozeroy", fillcolor="rgba(124,92,255,0.10)",
        hovertemplate="%{x|%d %b %Y}<br>Account: %{y:.2f}<extra></extra>",
    ))
    fig.add_hline(y=100, line_color=style.BORDER, line_dash="dot")
    lo, hi = min(y), max(y)
    pad = max((hi - lo) * 0.15, 0.5)
    fig.update_yaxes(range=[lo - pad, hi + pad])
    return style.style_fig(fig, 340)


def drawdown_chart(stats: dict):
    fig = go.Figure(go.Scatter(
        x=stats["dates"], y=stats["drawdown"], mode="lines",
        line=dict(color=style.RED, width=1.8),
        fill="tozeroy", fillcolor="rgba(240,82,79,0.15)",
        hovertemplate="%{x|%d %b %Y}<br>Drawdown: %{y:.2f}%<extra></extra>",
    ))
    fig.add_hline(y=-8, line_color=style.MUTED, line_dash="dot",
                  annotation_text="8% limit", annotation_font_color=style.MUTED)
    return style.style_fig(fig, 260)


def donut_chart(stats: dict):
    fig = go.Figure(go.Pie(
        labels=["Wins", "Losses", "Break-even"],
        values=[stats["wins"], stats["losses"], stats["flat"]],
        hole=0.72, sort=False, textinfo="none",
        marker=dict(colors=[style.GREEN, style.RED, style.MUTED],
                    line=dict(color=style.CARD, width=3)),
    ))
    fig.add_annotation(text=f"<b>{stats['win_rate']:.0f}%</b>", showarrow=False,
                       font=dict(size=28, color=style.TEXT))
    return style.style_fig(fig, 230)


def calendar_chart(trades: pd.DataFrame, year: int, month: int):
    daily = trades.groupby(trades["date"].dt.date)["result_pct"].sum()
    z, text = [], []
    for week in calendar.Calendar(firstweekday=0).monthdatescalendar(year, month):
        z_row, t_row = [], []
        for d in week:
            if d.month != month:
                z_row.append(None)
                t_row.append("")
            elif d in daily.index:
                v = float(daily[d])
                z_row.append(v)
                t_row.append(f"{d.day}<br><b>{v:+.2f}%</b>")
            else:
                z_row.append(0.0)
                t_row.append(f"{d.day}")
        z.append(z_row)
        text.append(t_row)
    bound = max([abs(v) for row in z for v in row if v is not None] + [0.5])
    fig = go.Figure(go.Heatmap(
        z=z, text=text, texttemplate="%{text}", x=list(calendar.day_abbr),
        y=list(range(len(z))), zmin=-bound, zmax=bound, xgap=5, ygap=5,
        colorscale=[[0, style.RED], [0.5, "#1A2230"], [1, style.GREEN]],
        showscale=False, hoverinfo="skip",
    ))
    fig.update_yaxes(autorange="reversed", showticklabels=False, gridcolor="rgba(0,0,0,0)")
    fig.update_xaxes(side="top")
    return style.style_fig(fig, 330)


def instrument_chart(trades: pd.DataFrame):
    by = trades.groupby("instrument")["result_pct"].sum().sort_values()
    fig = go.Figure(go.Bar(
        x=by.values, y=by.index, orientation="h",
        marker_color=[style.GREEN if v >= 0 else style.RED for v in by.values],
        hovertemplate="%{y}: %{x:+.2f}%<extra></extra>",
    ))
    fig.update_xaxes(gridcolor=style.GRID)
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)")
    return style.style_fig(fig, 330)


def r_distribution_chart(trades: pd.DataFrame):
    r = trades["r_multiple"].astype(float)
    fig = go.Figure(go.Histogram(
        x=r, xbins=dict(size=0.5), marker_color=style.PURPLE,
        marker_line=dict(color=style.CARD, width=1),
        hovertemplate="R %{x}<br>%{y} trades<extra></extra>",
    ))
    fig.add_vline(x=0, line_color=style.MUTED, line_dash="dot")
    return style.style_fig(fig, 260)


def net_daily_chart(trades: pd.DataFrame):
    daily = trades.groupby(trades["date"].dt.normalize())["result_pct"].sum()
    fig = go.Figure(go.Bar(
        x=daily.index, y=daily.values,
        marker_color=[style.GREEN if v >= 0 else style.RED for v in daily.values],
        hovertemplate="%{x|%d %b %Y}<br>%{y:+.2f}%<extra></extra>",
    ))
    fig.add_hline(y=0, line_color=style.BORDER)
    return style.style_fig(fig, 300)


def gauge_chart(stats: dict):
    pf = stats["profit_factor"]
    value = 3.0 if pf is None else pf
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value,
        number=dict(valueformat=".2f", font=dict(color=style.TEXT, size=34)),
        gauge=dict(
            axis=dict(range=[0, 3], tickcolor=style.MUTED, tickfont=dict(color=style.MUTED)),
            bar=dict(color=style.PURPLE, thickness=0.28),
            bgcolor="rgba(0,0,0,0)", borderwidth=0,
            steps=[
                dict(range=[0, 1], color="rgba(240,82,79,0.25)"),
                dict(range=[1, 2], color="rgba(138,148,166,0.18)"),
                dict(range=[2, 3], color="rgba(34,197,94,0.25)"),
            ],
            threshold=dict(line=dict(color=style.TEXT, width=2), thickness=0.8, value=1),
        ),
    ))
    return style.style_fig(fig, 230)


def discipline_score(trades: pd.DataFrame, s: dict):
    """My own 0-100 blend of six habits. It is a guide, not an industry standard."""
    pf = s["profit_factor"]
    pf_score = 100 if pf is None else min(pf / 3, 1) * 100
    if s["avg_win"] <= 0:
        payoff = 0
    elif s["avg_loss"] == 0:
        payoff = 100
    else:
        payoff = min((s["avg_win"] / abs(s["avg_loss"])) / 3, 1) * 100
    dd_score = max(0.0, 100 - abs(s["max_drawdown"]) / 10 * 100)
    monthly = trades.groupby(trades["date"].dt.to_period("M"))["result_pct"].sum()
    consistency = (monthly > 0).mean() * 100
    memo_cov = (trades["memo"].fillna("").astype(str).str.strip() != "").mean() * 100
    scores = {
        "Win rate": s["win_rate"],
        "Profit factor": pf_score,
        "Win/loss size": payoff,
        "Drawdown control": dd_score,
        "Consistency": consistency,
        "Memo coverage": memo_cov,
    }
    return scores, sum(scores.values()) / len(scores)


def radar_chart(scores: dict):
    labels, values = list(scores), list(scores.values())
    fig = go.Figure(go.Scatterpolar(
        r=values + values[:1], theta=labels + labels[:1], fill="toself",
        line=dict(color=style.PURPLE, width=2), fillcolor="rgba(124,92,255,0.25)",
        hovertemplate="%{theta}: %{r:.0f}<extra></extra>",
    ))
    fig.update_layout(polar=dict(
        bgcolor="rgba(0,0,0,0)",
        radialaxis=dict(range=[0, 100], showticklabels=False, gridcolor=style.GRID, linecolor=style.GRID),
        angularaxis=dict(gridcolor=style.GRID, linecolor=style.GRID),
    ))
    style.style_fig(fig, 290)
    fig.update_layout(margin=dict(l=50, r=50, t=20, b=20))
    return fig


def cumulative_instrument_chart(trades: pd.DataFrame):
    palette = [style.PURPLE, style.GREEN, "#F5B544", "#38BDF8", style.RED, "#E879F9"]
    fig = go.Figure()
    for i, (name, g) in enumerate(trades.sort_values("date").groupby("instrument")):
        fig.add_trace(go.Scatter(
            x=g["date"], y=g["result_pct"].cumsum(), mode="lines", name=name,
            line=dict(color=palette[i % len(palette)], width=2),
            hovertemplate=name + "<br>%{x|%d %b %Y}: %{y:+.2f}%<extra></extra>",
        ))
    style.style_fig(fig, 300)
    fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.12, x=0))
    return fig


def line_chart(series: pd.Series, title: str):
    fig = go.Figure(go.Scatter(
        x=series.index, y=series.values, mode="lines",
        line=dict(color=style.PURPLE, width=2),
        hovertemplate="%{x|%d %b %Y}<br>%{y:,.2f}<extra></extra>",
    ))
    return style.style_fig(fig, 230)


# ---------------------------------------------------------------
# Memo helpers
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# Memo screenshots
# ---------------------------------------------------------------
MAX_SHOTS = 6
SHOT_TYPES = ["png", "jpg", "jpeg", "webp"]


def prepare_image(uploaded) -> bytes:
    """Shrink a screenshot and save it as JPEG so it stays small."""
    from PIL import Image

    img = Image.open(uploaded)
    img.thumbnail((1800, 1800))
    if img.mode != "RGB":
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88, optimize=True)
    return buf.getvalue()


def collect_shots(files, captions_text: str) -> list:
    """Turn uploaded files plus a caption-per-line box into (caption, bytes) pairs."""
    files = list(files or [])
    if len(files) > MAX_SHOTS:
        st.warning(f"Only the first {MAX_SHOTS} screenshots were used.")
        files = files[:MAX_SHOTS]
    lines = [c.strip() for c in (captions_text or "").splitlines()]
    shots = []
    for i, f in enumerate(files):
        caption = lines[i] if i < len(lines) and lines[i] else f"Chart {i + 1}"
        shots.append((caption, prepare_image(f)))
    return shots


@st.cache_data(ttl=600)
def cached_images(store_name: str, memo_name: str) -> list:
    return store.memo_images(memo_name)


def show_memo(name: str, content: str):
    """Show a memo's text, then its chart screenshots."""
    text = re.sub(r"^!\[[^\]]*\]\(images/[^)]+\)\s*$", "", content, flags=re.M)
    text = text.replace("\n## Charts\n", "\n")
    st.markdown(text)
    for caption, data in cached_images(store.name, name):
        st.image(data, caption=caption)


def build_memo(f: dict) -> str:
    return f"""# Macro Trade Memo: {f['instrument']} ({f['direction']})

**Date:** {f['date']}  |  **Catalyst:** {f['catalyst']}  |  **Horizon:** {f['horizon']}

## 1. Thesis
{f['thesis']}

## 2. Macro backdrop
- **Inflation:** {f['inflation']}
- **Fed policy / dot plot:** {f['fed']}
- **Yields:** {f['yields']}
- **Risk sentiment (S&P 500):** {f['sentiment']}

## 3. What the market is pricing vs. what I expect
{f['mispricing']}

## 4. Cross-asset check
{f['cross_asset']}

## 5. Trade plan
- **Entry:** {f['entry']}
- **Stop-loss (invalidation):** {f['stop']}
- **Target:** {f['target']}
- **Risk per trade:** {f['risk']}% of account
- **Why this instrument:** {f['why_instrument']}

## 6. What would prove me wrong
{f['wrong_if']}
"""


def list_memos() -> list:
    return store.memo_names()


# ---------------------------------------------------------------
# Pages
# ---------------------------------------------------------------
# ----- Dashboard widgets: name -> (is_wide, draw function) -----
def w_growth(trades, s):
    st.plotly_chart(equity_chart(s), width="stretch")


def w_net_daily(trades, s):
    st.plotly_chart(net_daily_chart(trades), width="stretch")


def w_win_rate(trades, s):
    st.plotly_chart(donut_chart(s), width="stretch")
    st.caption(f"Average win {s['avg_win']:+.2f}%  |  Average loss {s['avg_loss']:+.2f}%")


def w_profit_factor(trades, s):
    st.plotly_chart(gauge_chart(s), width="stretch")
    if s["profit_factor"] is None:
        st.caption("No losing trades yet, so profit factor can't be calculated.")
    else:
        st.caption("Above 1 means winners outweigh losers.")


def w_score(trades, s):
    scores, overall = discipline_score(trades, s)
    st.plotly_chart(radar_chart(scores), width="stretch")
    st.caption(f"Discipline score: {overall:.0f} out of 100. This is my own blend "
               "of six habits, not an industry standard.")


def w_calendar(trades, s):
    months = sorted({(d.year, d.month) for d in trades["date"]}, reverse=True)
    pick = st.selectbox(
        "Month", months, label_visibility="collapsed", key="cal_month",
        format_func=lambda ym: f"{calendar.month_name[ym[1]]} {ym[0]}",
    )
    st.plotly_chart(calendar_chart(trades, pick[0], pick[1]), width="stretch")


def w_instrument(trades, s):
    st.plotly_chart(instrument_chart(trades), width="stretch")


def w_cumulative(trades, s):
    st.plotly_chart(cumulative_instrument_chart(trades), width="stretch")
    st.caption("Running total of trade results for each instrument.")


def w_drawdown(trades, s):
    st.plotly_chart(drawdown_chart(s), width="stretch")


def w_r_dist(trades, s):
    st.plotly_chart(r_distribution_chart(trades), width="stretch")


def w_recent(trades, s):
    recent = s["trades_df"].iloc[::-1].head(10)[
        ["date", "instrument", "direction", "r_multiple", "result_pct", "notes"]
    ].copy()
    recent["date"] = recent["date"].dt.strftime("%d %b %Y")

    def colour(v):
        if pd.isna(v) or v == 0:
            return ""
        return f"color: {style.GREEN}" if v > 0 else f"color: {style.RED}"

    styled = recent.style.map(colour, subset=["r_multiple", "result_pct"]).format(
        {"r_multiple": "{:+.2f}R", "result_pct": "{:+.2f}%"}
    )
    st.dataframe(styled, width="stretch", hide_index=True)


WIDGETS = {
    "Account growth": (True, w_growth),
    "Net daily P&L": (True, w_net_daily),
    "Win rate": (False, w_win_rate),
    "Profit factor": (False, w_profit_factor),
    "Discipline score": (False, w_score),
    "Daily results calendar": (False, w_calendar),
    "Return by instrument": (False, w_instrument),
    "Cumulative return by instrument": (False, w_cumulative),
    "Drawdown": (False, w_drawdown),
    "R-result distribution": (False, w_r_dist),
    "Recent trades": (True, w_recent),
}
DEFAULT_WIDGETS = [
    "Account growth", "Win rate", "Profit factor", "Net daily P&L",
    "Discipline score", "Daily results calendar", "Return by instrument",
    "Drawdown", "Recent trades",
]


def load_widget_choice() -> list:
    saved = store.get_widgets() or []
    valid = [w for w in saved if w in WIDGETS]
    return valid or DEFAULT_WIDGETS


def draw_widget(name, trades, s):
    with st.container(border=True):
        style.card_title(name)
        WIDGETS[name][1](trades, s)


def render_widgets(selected, trades, s):
    """Wide widgets take a full row. Other widgets sit two to a row."""
    pending = []

    def flush():
        if pending:
            cols = st.columns(2)
            for col, name in zip(cols, pending):
                with col:
                    draw_widget(name, trades, s)
            pending.clear()

    for name in selected:
        if WIDGETS[name][0]:
            flush()
            draw_widget(name, trades, s)
        else:
            pending.append(name)
            if len(pending) == 2:
                flush()
    flush()


def is_owner() -> bool:
    return storage.is_owner(store)


@st.cache_data(ttl=60)
def onboarding_status(store_name: str) -> list:
    """First-run steps as (label, page, hint, done). Cleared whenever you save something."""
    return [
        ("Save your first daily notes", "Daily Screen",
         "Record the FedWatch odds and your read of the market.", not store.read_notes().empty),
        ("Write your first trade memo", "Memo Builder",
         "Put your thesis in writing before the next big event.", len(store.memo_names()) > 0),
        ("Log your first trade", "Trade Log",
         "Enter entry, stop and exit to get your first R-multiple.", not store.read_trades().empty),
        ("Add a post-mortem to a memo", "Memo Builder",
         "Review what happened, even if you were wrong.", store.has_postmortem()),
    ]


def go_to(page: str):
    """Button callback: jump to another page in the sidebar."""
    st.session_state["nav"] = page


def onboarding_card():
    """A short checklist for first-time users. Disappears when all steps are done."""
    steps = onboarding_status(store.name)
    if all(done for _, _, _, done in steps):
        return
    with st.container(border=True):
        style.card_title("Get started")
        st.caption("Four steps to your first complete trade record.")
        st.markdown(style.checklist_html([(l, h, d) for l, _, h, d in steps]),
                    unsafe_allow_html=True)
        nxt = next(((l, p) for l, p, _, d in steps if not d), None)
        if nxt:
            st.button(f"{nxt[0]}  →", key="next_step", type="primary",
                      on_click=go_to, args=(nxt[1],))


def page_dashboard():
    style.page_header("Dashboard", "Your results first, then the detail behind them.")
    demo = st.session_state.get("demo", False)
    if demo:
        style.demo_banner()
    elif is_owner():
        onboarding_card()

    all_trades = get_trades()
    if all_trades.empty:
        st.info("No trades yet. Log your first trade in the Trade Log page, "
                "or switch on demo data in the sidebar to preview this dashboard.")
        return

    f1, f2, _ = st.columns([1, 2, 2])
    period = f1.selectbox("Period", ["All time", "30 days", "90 days", "1 year"])
    instruments = f2.multiselect("Instruments", sorted(all_trades["instrument"].unique()))
    trades = filter_trades(all_trades, period, instruments)
    if trades.empty:
        st.info("No trades match these filters.")
        return
    s = trade_stats(trades)

    cols = st.columns(4)
    with cols[0]:
        style.kpi_card("Net return", f"{s['total_return']:+.2f}%",
                       f"{s['trades']} trades", "good" if s["total_return"] >= 0 else "bad")
    with cols[1]:
        style.kpi_card("Average R", f"{s['avg_r']:+.2f}", "Result per unit of risk",
                       "good" if s["avg_r"] >= 0 else "bad")
    with cols[2]:
        style.kpi_card("Win rate", f"{s['win_rate']:.0f}%",
                       f"{s['wins']} wins, {s['losses']} losses")
    with cols[3]:
        style.kpi_card("Max drawdown", f"{s['max_drawdown']:.2f}%", "Limit: 8%",
                       "bad" if s["max_drawdown"] < -8 else "neutral")
    st.write("")

    with st.expander("Customize dashboard"):
        if "widgets_saved" not in st.session_state:
            st.session_state["widgets_saved"] = load_widget_choice()
        saved = st.session_state["widgets_saved"]
        chosen = st.multiselect(
            "Widgets, shown in the order you pick them", list(WIDGETS),
            default=saved, key="widget_choice",
        )
        if is_owner() and chosen and chosen != saved:
            store.set_widgets(chosen)
            st.session_state["widgets_saved"] = chosen
        elif not is_owner():
            st.caption("Your changes apply to this visit only.")
    if not chosen:
        st.info("Pick at least one widget in Customize dashboard.")
        return
    render_widgets(chosen, trades, s)


def page_daily_screen():
    style.page_header("Daily Macro Screen",
                      "Check each driver, then write one line: does it agree with my thesis?")

    c1, c2 = st.columns([1, 3])
    start = c1.date_input("Show data from", date.today().replace(year=date.today().year - 1))
    chosen = c2.multiselect("Series", list(SCREEN), default=list(SCREEN)[:4])

    loaded = {}
    for name in chosen:
        series = get_series(name, str(start))
        if series is not None and not series.empty:
            loaded[name] = series

    if loaded:
        cols = st.columns(len(loaded))
        for col, (name, series) in zip(cols, loaded.items()):
            last = float(series.iloc[-1])
            prev = float(series.iloc[-6]) if len(series) > 5 else float(series.iloc[0])
            change = last - prev
            with col:
                style.kpi_card(name, f"{last:,.2f}", f"{change:+.2f} vs 5 days ago",
                               "good" if change >= 0 else "bad")
        st.write("")
        chart_cols = st.columns(2)
        for i, (name, series) in enumerate(loaded.items()):
            with chart_cols[i % 2], st.container(border=True):
                style.card_title(name)
                st.plotly_chart(line_chart(series, name), width="stretch")

    if not is_owner():
        return
    with st.container(border=True):
        style.card_title("Today's notes")
        with st.form("daily_notes"):
            fedwatch = st.text_input("FedWatch: market-implied odds for the next FOMC")
            cot = st.text_input("COT: are leveraged funds crowded long or short gold?")
            view = st.text_area("One-line read: do the drivers agree with my thesis?")
            if st.form_submit_button("Save today's notes", type="primary"):
                store.add_note({"date": str(date.today()), "fedwatch": fedwatch,
                                "cot": cot, "view": view})
                onboarding_status.clear()
                st.success("Saved.")
        notes = store.read_notes()
        if not notes.empty:
            st.dataframe(notes.iloc[::-1], width="stretch", hide_index=True)


def page_memo_builder():
    style.page_header("Memo Builder",
                      "Write your idea before the event. Review it after.")
    if not is_owner():
        st.warning("Only the owner can edit memos.")
        return
    tab_new, tab_post = st.tabs(["Write a new memo", "Add a post-mortem"])

    with tab_new:
        with st.form("memo_form"):
            c1, c2, c3 = st.columns(3)
            instrument = c1.text_input("Instrument", "XAU/USD")
            direction = c2.selectbox("Direction", ["Long", "Short"])
            horizon = c3.text_input("Time horizon", "1-2 weeks")
            c4, c5 = st.columns(2)
            memo_date = c4.date_input("Memo date", date.today())
            catalyst = c5.text_input("Catalyst (e.g. CPI, FOMC, NFP)")

            thesis = st.text_area("Thesis (2-3 sentences)")
            inflation = st.text_input("Inflation: latest data vs. expectations")
            fed = st.text_input("Fed policy / dot plot")
            yields = st.text_input("Yields: 2Y, 10Y, and real yield direction")
            sentiment = st.text_input("Risk sentiment: S&P 500 trend")
            mispricing = st.text_area("What is the market pricing vs. what I expect?")
            cross_asset = st.text_area(
                "Cross-asset check: if I'm right, what should yields, DXY and S&P 500 do?"
            )
            c6, c7, c8, c9 = st.columns(4)
            entry = c6.text_input("Entry")
            stop = c7.text_input("Stop-loss")
            target = c8.text_input("Target")
            risk = c9.number_input("Risk % of account", 0.1, 5.0, 0.5, 0.1)
            why_instrument = st.text_input("Why this instrument (spot / futures / options)?")
            wrong_if = st.text_area("What would prove me wrong?")

            shots_files = st.file_uploader(
                "Chart screenshots (optional)", type=SHOT_TYPES, accept_multiple_files=True,
                help="In TradingView, click the camera icon above the chart and choose Save image.",
            )
            shots_captions = st.text_area(
                "Captions, one per line in the same order as the images (optional)", height=80,
            )

            if st.form_submit_button("Save memo", type="primary"):
                fields = dict(
                    instrument=instrument, direction=direction, horizon=horizon,
                    date=memo_date, catalyst=catalyst, thesis=thesis,
                    inflation=inflation, fed=fed, yields=yields, sentiment=sentiment,
                    mispricing=mispricing, cross_asset=cross_asset, entry=entry,
                    stop=stop, target=target, risk=risk,
                    why_instrument=why_instrument, wrong_if=wrong_if,
                )
                safe = instrument.replace("/", "").replace(" ", "").lower()
                name = f"{memo_date}-{safe}.md"
                store.save_memo(name, build_memo(fields))
                shots = collect_shots(shots_files, shots_captions)
                if shots:
                    store.add_memo_images(name, shots)
                    cached_images.clear()
                onboarding_status.clear()
                st.success(f"Saved {name}" + (f" with {len(shots)} screenshot(s)" if shots else ""))

    with tab_post:
        names = store.memo_names()
        if not names:
            st.info("No memos yet. Write your first one in the other tab.")
        else:
            pick = st.selectbox("Memo", names)
            text = store.read_memo(pick)
            with st.container(border=True):
                show_memo(pick, text)

            with st.container(border=True):
                style.card_title("Add screenshots")
                st.caption("For example, an 'after' chart showing how the trade played out.")
                n = st.session_state.get("shot_round", 0)
                more_files = st.file_uploader(
                    "Chart screenshots", type=SHOT_TYPES, accept_multiple_files=True,
                    key=f"pm_shots_{n}",
                )
                more_captions = st.text_area(
                    "Captions, one per line in the same order (optional)", height=80,
                    key=f"pm_caps_{n}",
                )
                if st.button("Add screenshots") and more_files:
                    store.add_memo_images(pick, collect_shots(more_files, more_captions))
                    cached_images.clear()
                    st.session_state["shot_round"] = n + 1
                    st.rerun()

            result = st.text_area(
                "What happened, and what did I learn? (3 sentences is enough)"
            )
            if st.button("Add post-mortem", type="primary") and result.strip():
                if storage.POSTMORTEM_MARK in text:
                    st.error("This memo already has a post-mortem.")
                else:
                    store.save_memo(pick, text + f"\n{storage.POSTMORTEM_MARK}\n{result}\n")
                    onboarding_status.clear()
                    st.success("Post-mortem added.")


def page_trade_log():
    style.page_header("Trade Log", "Log every trade, including the losers.")
    if not is_owner():
        st.warning("Only the owner can edit the trade log.")
        return
    if st.session_state.get("demo", False):
        style.demo_banner()
        st.info("Turn off demo data in the sidebar to log real trades.")
        return

    with st.container(border=True):
        with st.form("trade_form"):
            c1, c2, c3 = st.columns(3)
            t_date = c1.date_input("Date", date.today())
            instrument = c2.text_input("Instrument", "XAU/USD")
            direction = c3.selectbox("Direction", ["Long", "Short"])
            c4, c5, c6, c7 = st.columns(4)
            entry = c4.number_input("Entry", value=0.0, format="%.2f")
            stop = c5.number_input("Stop-loss", value=0.0, format="%.2f")
            exit_price = c6.number_input("Exit", value=0.0, format="%.2f")
            risk_pct = c7.number_input("Risk % of account", 0.1, 5.0, 0.5, 0.1)
            memo_choice = st.selectbox("Linked memo (optional)", ["None"] + store.memo_names())
            notes = st.text_input("Notes")
            if st.form_submit_button("Add trade", type="primary"):
                if entry == stop:
                    st.error("Entry and stop-loss can't be the same.")
                else:
                    r = calc_r_multiple(entry, stop, exit_price)
                    store.add_trade({
                        "date": str(t_date), "instrument": instrument,
                        "direction": direction, "entry": float(entry), "stop": float(stop),
                        "exit": float(exit_price), "risk_pct": float(risk_pct),
                        "r_multiple": round(float(r), 2),
                        "result_pct": round(float(r * risk_pct), 3),
                        "memo": "" if memo_choice == "None" else memo_choice,
                        "notes": notes,
                    })
                    onboarding_status.clear()
                    st.success(f"Added: {r:+.2f}R ({r * risk_pct:+.2f}% of account).")

    trades = read_trades()
    if trades.empty:
        st.info("No trades logged yet.")
        return
    with st.container(border=True):
        style.card_title("All trades")
        view = trades.iloc[::-1].copy()
        view["date"] = view["date"].dt.strftime("%d %b %Y")
        st.dataframe(view, width="stretch", hide_index=True)
        if st.button("Delete the most recent trade"):
            store.delete_last_trade()
            onboarding_status.clear()
            st.rerun()


def page_portfolio():
    style.page_header("My Macro Portfolio",
                      "Written trade ideas, risk discipline, and post-mortems.")
    if st.session_state.get("demo", False):
        style.demo_banner()
    trades = get_trades()
    if not trades.empty:
        s = trade_stats(trades)
        cols = st.columns(4)
        with cols[0]:
            style.kpi_card("Trades", str(s["trades"]))
        with cols[1]:
            style.kpi_card("Win rate", f"{s['win_rate']:.0f}%")
        with cols[2]:
            style.kpi_card("Average R", f"{s['avg_r']:+.2f}")
        with cols[3]:
            style.kpi_card("Max drawdown", f"{s['max_drawdown']:.2f}%")
        st.write("")
    memos = store.all_memos()
    if not memos:
        st.info("No memos yet." + (" Write your first one in the Memo Builder." if is_owner() else ""))
    for name, content in memos:
        with st.expander(name.removesuffix(".md")):
            show_memo(name, content)


PAGES = {
    "Dashboard": page_dashboard,
    "Daily Screen": page_daily_screen,
    "Memo Builder": page_memo_builder,
    "Trade Log": page_trade_log,
    "Portfolio": page_portfolio,
}
OWNER_ONLY = {"Memo Builder", "Trade Log"}


def sidebar_login():
    """Password box for the hosted app. Hidden when running locally."""
    if not storage.password_is_set():
        if store.hosted:
            st.sidebar.warning("Editing is locked. Add owner_password to this app's secrets to unlock it.")
        return
    if is_owner():
        if st.sidebar.button("Log out"):
            storage.log_out()
            st.rerun()
    else:
        with st.sidebar.expander("Owner login"):
            entered = st.text_input("Password", type="password", key="owner_pw")
            if st.button("Unlock editing"):
                if storage.try_unlock(entered):
                    st.rerun()
                else:
                    st.error("Wrong password.")


ICONS = {"Dashboard": "📊", "Daily Screen": "🌍", "Memo Builder": "📝",
         "Trade Log": "📒", "Portfolio": "🗂️"}

style.sidebar_brand()
owner = is_owner()
visible_pages = [p for p in PAGES if owner or p not in OWNER_ONLY]
if st.session_state.get("nav") not in visible_pages:
    st.session_state["nav"] = visible_pages[0]
choice = st.sidebar.radio(
    "Navigate", visible_pages, key="nav", label_visibility="collapsed",
    format_func=lambda p: f"{ICONS.get(p, '•')}  {p}",
)
st.sidebar.divider()
if owner:
    st.sidebar.toggle("Preview with demo data", key="demo")
else:
    st.session_state["demo"] = False
sidebar_login()
if owner:
    role = "Signed in as owner" if storage.password_is_set() else "Owner mode (running locally)"
else:
    role = "Viewing as visitor"
style.sidebar_status(role, store.name, owner)

try:
    PAGES[choice]()
except storage.StorageError as err:
    st.error(str(err))
    st.info("Check the Supabase URL and key in your app's secrets, and that you ran "
            "supabase_setup.sql in the Supabase SQL editor.")
