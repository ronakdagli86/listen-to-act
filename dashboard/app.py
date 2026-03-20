"""
ListenToAct — Streamlit Dashboard
CP Prompt-X Hackathon Edition
Run with: streamlit run dashboard/app.py
"""

import json
import os
import sys
import glob
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from collections import Counter
from pathlib import Path

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from dotenv import load_dotenv
load_dotenv(os.path.join(PROJECT_ROOT, ".env"), override=True)

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./output")

QUESTIONS = {
    "Q1":  ("Discovery",          "Remodeling entire kitchen or just cabinets?"),
    "Q2":  ("Discovery",          "Primary home or rental property?"),
    "Q3":  ("Discovery",          "Approximate kitchen size/layout?"),
    "Q4":  ("Discovery",          "Keep same layout or redesign?"),
    "Q5":  ("Qualification",      "Preferred cabinet style?"),
    "Q6":  ("Qualification",      "Preferred color or finish?"),
    "Q7":  ("Qualification",      "Budget range?"),
    "Q8":  ("Qualification",      "Schedule design consultation?"),
    "Q9":  ("Sales",              "Thoughts on design proposal?"),
    "Q10": ("Sales",              "Comparing quotes from other companies?"),
    "Q11": ("Sales",              "What materials are competitors offering?"),
    "Q12": ("Sales",              "Help reviewing competitor quote?"),
    "Q13": ("Objection Handling", "Concerns about pricing or materials?"),
    "Q14": ("Objection Handling", "Interest in soft-close drawers / organizers?"),
    "Q15": ("Objection Handling", "Concerns about delivery or installation?"),
}
STAGE_ORDER = ["Discovery", "Qualification", "Sales", "Objection Handling"]

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ListenToAct",
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Theme session state ───────────────────────────────────────────────────────
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False

dark = st.session_state.dark_mode

# ── Theme tokens ──────────────────────────────────────────────────────────────
if dark:
    BG        = "#0d0f18"
    SURFACE   = "#161925"
    BORDER    = "#252a3d"
    TEXT      = "#e2e8f0"
    SUBTEXT   = "#94a3b8"
    MUTED     = "#475569"
    SIDEBAR   = "#0a0c14"
    CHART_BG  = "rgba(0,0,0,0)"
    GRID_COL  = "#1e2235"
    AXIS_COL  = "#475569"
else:
    BG        = "#f8fafc"
    SURFACE   = "#ffffff"
    BORDER    = "#e2e8f0"
    TEXT      = "#1e293b"
    SUBTEXT   = "#475569"
    MUTED     = "#94a3b8"
    SIDEBAR   = "#f1f5f9"
    CHART_BG  = "rgba(0,0,0,0)"
    GRID_COL  = "#e2e8f0"
    AXIS_COL  = "#94a3b8"

SCORE_GREEN_BG  = "#dcfce7" if not dark else "#0f2d1c"
SCORE_GREEN_TXT = "#16a34a" if not dark else "#4ade80"
SCORE_GREEN_BDR = "#86efac" if not dark else "#16a34a"
SCORE_YEL_BG    = "#fef9c3" if not dark else "#2a2000"
SCORE_YEL_TXT   = "#ca8a04" if not dark else "#fbbf24"
SCORE_YEL_BDR   = "#fde047" if not dark else "#d97706"
SCORE_RED_BG    = "#fee2e2" if not dark else "#2d0f0f"
SCORE_RED_TXT   = "#dc2626" if not dark else "#f87171"
SCORE_RED_BDR   = "#fca5a5" if not dark else "#dc2626"

PILL_POS_BG  = "#dcfce7" if not dark else "#0f2d1c"
PILL_POS_TXT = "#16a34a" if not dark else "#4ade80"
PILL_NEG_BG  = "#fee2e2" if not dark else "#2d0f0f"
PILL_NEG_TXT = "#dc2626" if not dark else "#f87171"
PILL_NEU_BG  = "#f1f5f9" if not dark else "#1e2235"
PILL_NEU_TXT = "#64748b" if not dark else "#94a3b8"
PILL_MIX_BG  = "#fef9c3" if not dark else "#2a1f00"
PILL_MIX_TXT = "#b45309" if not dark else "#fbbf24"
PILL_STG_BG  = "#dbeafe" if not dark else "#0f1e38"
PILL_STG_TXT = "#2563eb" if not dark else "#60a5fa"
PILL_FLG_BG  = "#fee2e2" if not dark else "#2d0f0f"
PILL_FLG_TXT = "#dc2626" if not dark else "#f87171"

# ── Inject CSS ────────────────────────────────────────────────────────────────
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

*, body, [class*="css"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}}

/* Page & app background */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"],
.main .block-container {{ background-color: {BG} !important; }}

/* Metric cards */
[data-testid="metric-container"] {{
    background: {SURFACE} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 12px !important;
    padding: 18px 20px !important;
    box-shadow: 0 1px 3px rgba(0,0,0,{'0.15' if dark else '0.06'});
}}
[data-testid="stMetricValue"] {{
    font-size: 1.7rem !important; font-weight: 700 !important;
    color: {TEXT} !important;
}}
[data-testid="stMetricLabel"] {{
    font-size: 0.7rem !important; font-weight: 600 !important;
    color: {MUTED} !important; text-transform: uppercase !important;
    letter-spacing: 0.07em !important;
}}

/* Sidebar */
[data-testid="stSidebar"] {{
    background-color: {SIDEBAR} !important;
    border-right: 1px solid {BORDER} !important;
}}

/* Tabs */
[data-testid="stTabs"] button {{
    font-family: 'Inter', sans-serif !important;
    font-size: 0.82rem !important; font-weight: 500 !important;
    color: {SUBTEXT} !important;
}}

/* Text areas, inputs */
textarea, input {{ background: {SURFACE} !important; color: {TEXT} !important; border-color: {BORDER} !important; }}

/* Expanders */
[data-testid="stExpander"] {{ background: {SURFACE} !important; border: 1px solid {BORDER} !important; border-radius: 10px !important; }}
[data-testid="stExpanderDetails"] {{ background: {SURFACE} !important; }}

/* General text */
p, span, div, label {{ color: {TEXT}; }}
.stMarkdown p {{ color: {SUBTEXT}; font-size: 0.88rem; }}
h1, h2, h3 {{ color: {TEXT} !important; }}
hr {{ border-color: {BORDER} !important; }}

/* Selectbox */
[data-testid="stSelectbox"] > div > div {{
    background: {SURFACE} !important;
    border-color: {BORDER} !important;
    color: {TEXT} !important;
}}

/* Progress bar track */
[data-testid="stProgressBar"] > div {{ background: {BORDER} !important; }}
</style>
""", unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────────────────
def score_colors(score):
    if score >= 7:
        return SCORE_GREEN_BG, SCORE_GREEN_TXT, SCORE_GREEN_BDR
    if score >= 5:
        return SCORE_YEL_BG, SCORE_YEL_TXT, SCORE_YEL_BDR
    return SCORE_RED_BG, SCORE_RED_TXT, SCORE_RED_BDR

def score_label(score):
    if score >= 9: return "Excellent"
    if score >= 7: return "Good"
    if score >= 5: return "Average"
    if score >= 3: return "Poor"
    return "Very Poor"

def pill_colors(kind):
    return {
        "positive": (PILL_POS_BG, PILL_POS_TXT),
        "negative": (PILL_NEG_BG, PILL_NEG_TXT),
        "neutral":  (PILL_NEU_BG, PILL_NEU_TXT),
        "mixed":    (PILL_MIX_BG, PILL_MIX_TXT),
        "stage":    (PILL_STG_BG, PILL_STG_TXT),
        "flag":     (PILL_FLG_BG, PILL_FLG_TXT),
    }.get(kind, (PILL_NEU_BG, PILL_NEU_TXT))

def render_pill(text, kind):
    bg, fg = pill_colors(kind)
    return (f'<span style="display:inline-block;padding:3px 10px;border-radius:20px;'
            f'font-size:0.7rem;font-weight:600;margin-right:5px;'
            f'background:{bg};color:{fg}">{text}</span>')

def dur_str(d):
    d = d or 0
    if d < 10: return "N/A"
    return f"{int(d//60)}m {int(d%60)}s"

def flag_html(flags):
    labels = {"escalation_risk":"Escalation","compliance_concern":"Compliance",
              "upsell_opportunity":"Upsell 💡","churn_risk":"Churn Risk"}
    return "".join(render_pill(label, "flag") for k, label in labels.items() if flags.get(k))

def chart_layout(height=240, margin=None):
    m = margin or dict(l=0, r=20, t=10, b=0)
    return dict(
        height=height, margin=m,
        paper_bgcolor=CHART_BG, plot_bgcolor=CHART_BG,
        font=dict(color=TEXT, family="Inter, sans-serif"),
    )

def section(title):
    st.markdown(
        f'<div style="font-size:0.68rem;font-weight:700;color:{MUTED};'
        f'text-transform:uppercase;letter-spacing:0.1em;'
        f'padding-bottom:10px;margin-bottom:16px;'
        f'border-bottom:1px solid {BORDER}">{title}</div>',
        unsafe_allow_html=True
    )

# ── Data loading ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=30)
def load_results() -> list:
    files = glob.glob(os.path.join(OUTPUT_DIR, "*.json"))
    results = []
    for f in sorted(files):
        try:
            with open(f) as fp:
                results.append(json.load(fp))
        except Exception:
            pass
    return results

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    # Theme toggle at very top
    tog_col, lbl_col = st.columns([1, 3])
    with tog_col:
        if st.button("🌙" if not dark else "☀️", help="Toggle dark / light mode", use_container_width=True):
            st.session_state.dark_mode = not st.session_state.dark_mode
            st.rerun()
    with lbl_col:
        st.markdown(f"<span style='font-size:0.8rem;color:{MUTED}'>{'Dark mode' if dark else 'Light mode'}</span>", unsafe_allow_html=True)

    st.markdown(f"## 🎧 ListenToAct")
    st.caption("AI-Powered Call Intelligence")
    st.divider()

    st.markdown("**Process Calls**")
    mode = st.radio("Source", ["Freshcaller API", "Local Folder"], label_visibility="collapsed")

    if mode == "Freshcaller API":
        hours = st.slider("Calls from last N hours", 1, 72, 24)
        if st.button("Fetch & Analyze", type="primary", use_container_width=True):
            with st.spinner("Fetching from Freshcaller..."):
                import subprocess
                r = subprocess.run(
                    ["python3", "main.py", "--mode", "api", "--hours", str(hours)],
                    capture_output=True, text=True, cwd=PROJECT_ROOT
                )
                st.success("Done!") if r.returncode == 0 else st.error(r.stderr[-500:])
                st.cache_data.clear()
    else:
        if st.button("Process /recordings", type="primary", use_container_width=True):
            with st.spinner("Processing local recordings..."):
                import subprocess
                r = subprocess.run(
                    ["python3", "main.py", "--mode", "folder"],
                    capture_output=True, text=True, cwd=PROJECT_ROOT
                )
                st.success("Done!") if r.returncode == 0 else st.error(r.stderr[-500:])
                st.cache_data.clear()

    st.divider()
    page = st.radio("Navigation", ["Dashboard", "Sales Coverage", "Call Details"])
    st.divider()
    if st.button("↺ Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ── Load data ─────────────────────────────────────────────────────────────────
results = load_results()

if not results:
    st.title("ListenToAct 🎧")
    st.info("No analyzed calls yet. Use the sidebar to process recordings.")
    st.stop()

# ══════════════════════════════════════════════════════════════════════════════
# PAGE 1 — DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
if page == "Dashboard":
    # Header row with title + theme toggle shortcut
    h1, h2 = st.columns([4, 1])
    with h1:
        st.markdown(f"<h2 style='margin:0;color:{TEXT}'>Dashboard</h2>", unsafe_allow_html=True)
        st.caption("Real-time overview of all analyzed sales calls.")

    st.markdown("")

    total      = len(results)
    sentiments = Counter(r.get("sentiment", "neutral") for r in results)
    scores     = [r.get("call_score", 0) for r in results]
    avg_score  = round(sum(scores) / total, 1)
    good_calls = sum(1 for s in scores if s >= 7)
    poor_calls = sum(1 for s in scores if s <= 4)
    durations  = [(r.get("call_duration") or 0) for r in results]
    avg_dur    = round(sum(d for d in durations if d > 10) / max(sum(1 for d in durations if d > 10), 1) / 60, 1)
    avg_cov    = round(sum(r.get("questions_coverage_pct", 0) for r in results) / total)
    flagged    = sum(1 for r in results if any(r.get("flags", {}).values()))

    # ── KPI Cards ─────────────────────────────────────────────────────────────
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Total Calls",      total)
    k2.metric("Avg Call Score",   f"{avg_score} / 10")
    k3.metric("Good Calls (7+)",  good_calls,  delta=f"{round(good_calls/total*100)}%")
    k4.metric("Poor Calls (≤4)",  poor_calls,  delta=f"-{round(poor_calls/total*100)}%" if poor_calls else "0%", delta_color="inverse")
    k5.metric("Avg Duration",     f"{avg_dur} min" if avg_dur > 0 else "N/A")
    k6.metric("Calls Flagged",    flagged)

    st.markdown("")

    # ── Charts ────────────────────────────────────────────────────────────────
    ch1, ch2, ch3 = st.columns([1.1, 1, 1.3])

    with ch1:
        section("Sentiment Breakdown")
        sent_map = {"positive": "Positive", "negative": "Negative", "neutral": "Neutral", "mixed": "Mixed"}
        sent_colors_map = {
            "Positive": "#22c55e" if not dark else "#4ade80",
            "Negative": "#ef4444" if not dark else "#f87171",
            "Neutral":  "#94a3b8",
            "Mixed":    "#f59e0b" if not dark else "#fbbf24",
        }
        labels = [sent_map.get(k, k) for k in sentiments.keys()]
        colors = [sent_colors_map.get(l, "#94a3b8") for l in labels]
        fig_pie = go.Figure(go.Pie(
            labels=labels,
            values=list(sentiments.values()),
            hole=0.55,
            marker=dict(colors=colors, line=dict(color=BG, width=3)),
            textinfo="label+percent",
            textfont=dict(size=11, color=TEXT),
            insidetextfont=dict(color=TEXT),
        ))
        fig_pie.update_layout(**chart_layout(240, dict(l=0, r=0, t=10, b=10)))
        fig_pie.update_layout(showlegend=False)
        st.plotly_chart(fig_pie, use_container_width=True)

    with ch2:
        section("Sales Pipeline Funnel")
        # Show cumulative calls that reached each stage (funnel: each stage includes all above)
        stages_count = Counter(r.get("sales_stage_reached", "Unknown") for r in results)
        stage_idx = {s: i for i, s in enumerate(STAGE_ORDER)}
        # A call "reached" a stage if it reached that stage OR any later stage
        funnel_vals = []
        for stage in STAGE_ORDER:
            reached = sum(
                1 for r in results
                if stage_idx.get(r.get("sales_stage_reached", ""), -1) >= stage_idx[stage]
            )
            funnel_vals.append(reached)
        funnel_colors = (["#3b82f6","#f59e0b","#22c55e","#ef4444"] if not dark
                         else ["#60a5fa","#fbbf24","#4ade80","#f87171"])
        fig_funnel = go.Figure(go.Funnel(
            y=STAGE_ORDER,
            x=funnel_vals,
            textinfo="value+percent initial",
            textposition="inside",
            textfont=dict(color="#ffffff", size=11),
            marker=dict(color=funnel_colors[:len(STAGE_ORDER)],
                        line=dict(width=1, color=BG)),
            connector=dict(line=dict(color=BORDER, width=1)),
        ))
        fig_funnel.update_layout(**chart_layout(240, dict(l=0, r=0, t=10, b=0)))
        fig_funnel.update_layout(
            yaxis=dict(color=SUBTEXT, tickfont=dict(size=10)),
        )
        st.plotly_chart(fig_funnel, use_container_width=True)

    with ch3:
        section("Score Distribution")
        # Group scores into bands for a cleaner pie
        bands = {"Excellent (9-10)": 0, "Good (7-8)": 0, "Average (5-6)": 0, "Poor (3-4)": 0, "Very Poor (1-2)": 0}
        for s in scores:
            if s >= 9:   bands["Excellent (9-10)"] += 1
            elif s >= 7: bands["Good (7-8)"] += 1
            elif s >= 5: bands["Average (5-6)"] += 1
            elif s >= 3: bands["Poor (3-4)"] += 1
            else:        bands["Very Poor (1-2)"] += 1
        band_labels = [k for k, v in bands.items() if v > 0]
        band_vals   = [v for v in bands.values() if v > 0]
        band_colors_light = ["#16a34a","#22c55e","#f59e0b","#ef4444","#991b1b"]
        band_colors_dark  = ["#4ade80","#86efac","#fbbf24","#f87171","#fca5a5"]
        bcolors = [c for c, v in zip(band_colors_light if not dark else band_colors_dark, bands.values()) if v > 0]
        fig_score_pie = go.Figure(go.Pie(
            labels=band_labels,
            values=band_vals,
            hole=0.5,
            marker=dict(colors=bcolors, line=dict(color=BG, width=3)),
            textinfo="label+percent",
            textfont=dict(size=10, color=TEXT),
        ))
        fig_score_pie.update_layout(**chart_layout(240, dict(l=0, r=0, t=10, b=10)))
        fig_score_pie.update_layout(showlegend=False)
        st.plotly_chart(fig_score_pie, use_container_width=True)

    # ── Call Cards ────────────────────────────────────────────────────────────
    st.markdown("")
    hdr_col, sort_col = st.columns([3, 2])
    with hdr_col:
        section(f"All Calls — {total} records")
    with sort_col:
        sort_by = st.selectbox("Sort", ["Score (High→Low)", "Score (Low→High)", "Sentiment"],
                               label_visibility="collapsed")

    sorted_results = sorted(results, key=lambda r: (
        -r.get("call_score", 0) if "High" in sort_by else
         r.get("call_score", 0) if "Low→High" in sort_by else
         r.get("sentiment", "z")
    ))

    for r in sorted_results:
        cid      = r.get("call_id", "N/A")
        score    = r.get("call_score", 0)
        sent     = r.get("sentiment", "neutral")
        stage    = r.get("sales_stage_reached", "—")
        outcome  = r.get("call_outcome", "—").replace("_", " ").title()
        summary  = r.get("summary", "—")
        duration = dur_str(r.get("call_duration"))
        agent    = r.get("agent_name", r.get("agent_id", "Unknown"))
        coverage = r.get("questions_coverage_pct", 0)
        flags    = r.get("flags", {})

        sc_bg, sc_fg, sc_bd = score_colors(score)
        sent_icons = {"positive":"● Positive","negative":"● Negative","neutral":"● Neutral","mixed":"● Mixed"}
        sent_label = sent_icons.get(sent, sent.title())

        pills = render_pill(sent_label, sent)
        if stage and stage != "—":
            pills += render_pill(stage, "stage")
        pills += flag_html(flags)

        st.markdown(f"""
<div style="background:{SURFACE};border:1px solid {BORDER};border-radius:14px;
            padding:18px 20px;margin-bottom:10px;display:flex;align-items:flex-start;gap:18px;">
  <div style="min-width:64px;height:64px;border-radius:12px;flex-shrink:0;
              background:{sc_bg};border:1px solid {sc_bd};
              display:flex;flex-direction:column;align-items:center;justify-content:center;">
    <span style="font-size:1.5rem;font-weight:800;color:{sc_fg};line-height:1">{score}</span>
    <span style="font-size:0.58rem;color:{sc_fg};opacity:0.75;margin-top:2px">/ 10</span>
  </div>
  <div style="flex:1;min-width:0">
    <div style="font-weight:600;font-size:0.92rem;color:{TEXT};margin-bottom:2px">
      Call #{cid} &nbsp;·&nbsp; {agent}
    </div>
    <div style="font-size:0.75rem;color:{MUTED};margin-bottom:8px">
      ⏱ {duration} &nbsp;·&nbsp; {outcome} &nbsp;·&nbsp; Q&A coverage: {coverage}%
    </div>
    <div style="margin-bottom:8px">{pills}</div>
    <div style="font-size:0.83rem;color:{SUBTEXT};line-height:1.55">{summary}</div>
  </div>
</div>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2 — SALES COVERAGE
# ══════════════════════════════════════════════════════════════════════════════
elif page == "Sales Coverage":
    st.markdown(f"<h2 style='color:{TEXT}'>Sales Question Coverage</h2>", unsafe_allow_html=True)
    st.caption("How consistently are agents covering each sales question across all calls?")

    if not any(r.get("sales_questions_coverage") for r in results):
        st.warning("No question coverage data yet. Re-run analysis to populate this page.")
        st.stop()

    q_asked    = {q: 0 for q in QUESTIONS}
    q_answered = {q: 0 for q in QUESTIONS}
    for r in results:
        cov = r.get("sales_questions_coverage", {})
        for q in QUESTIONS:
            if cov.get(q, {}).get("asked"):    q_asked[q]    += 1
            if cov.get(q, {}).get("answered"): q_answered[q] += 1

    # Stage cards
    section("Coverage by Stage")
    stage_colors_txt  = ["#3b82f6","#f59e0b","#22c55e","#ef4444"] if not dark else ["#60a5fa","#fbbf24","#4ade80","#f87171"]
    stage_colors_bg   = ["#dbeafe","#fef9c3","#dcfce7","#fee2e2"] if not dark else ["#0f1e38","#2a2000","#0f2d1c","#2d0f0f"]
    scols = st.columns(4)
    for i, stage in enumerate(STAGE_ORDER):
        stage_qs = [q for q, (s, _) in QUESTIONS.items() if s == stage]
        asked = sum(q_asked[q] for q in stage_qs)
        total_possible = len(stage_qs) * len(results)
        pct = round(asked / total_possible * 100) if total_possible else 0
        with scols[i]:
            st.markdown(f"""
<div style="background:{stage_colors_bg[i]};border-radius:12px;padding:16px 18px;margin-bottom:8px">
  <div style="font-size:0.7rem;font-weight:700;color:{stage_colors_txt[i]};
              text-transform:uppercase;letter-spacing:0.07em;margin-bottom:4px">{stage}</div>
  <div style="font-size:1.8rem;font-weight:800;color:{stage_colors_txt[i]}">{pct}%</div>
  <div style="font-size:0.72rem;color:{stage_colors_txt[i]};opacity:0.7">asked across all calls</div>
</div>
""", unsafe_allow_html=True)

    st.markdown("")

    # Question bar chart
    section("Question-by-Question Asked Rate")
    stage_bar_colors = (["#3b82f6","#3b82f6","#3b82f6","#3b82f6",
                          "#f59e0b","#f59e0b","#f59e0b","#f59e0b",
                          "#22c55e","#22c55e","#22c55e","#22c55e",
                          "#ef4444","#ef4444","#ef4444"]
                        if not dark else
                        ["#60a5fa","#60a5fa","#60a5fa","#60a5fa",
                         "#fbbf24","#fbbf24","#fbbf24","#fbbf24",
                         "#4ade80","#4ade80","#4ade80","#4ade80",
                         "#f87171","#f87171","#f87171"])
    q_labels, q_vals = [], []
    for q, (stage, text) in QUESTIONS.items():
        pct = round(q_asked[q] / len(results) * 100) if results else 0
        q_labels.append(f"{q}: {text[:52]}")
        q_vals.append(pct)

    fig_q = go.Figure(go.Bar(
        x=q_vals, y=q_labels, orientation="h",
        marker=dict(color=stage_bar_colors[:len(q_labels)]),
        text=[f"{v}%" for v in q_vals], textposition="outside",
        textfont=dict(color=TEXT),
    ))
    fig_q.update_layout(**chart_layout(480, dict(l=0, r=50, t=10, b=0)))
    fig_q.update_layout(
        xaxis=dict(title="% of calls", showgrid=True, gridcolor=GRID_COL, range=[0, 115], color=AXIS_COL, tickfont=dict(color=SUBTEXT)),
        yaxis=dict(showgrid=False, automargin=True, tickfont=dict(color=SUBTEXT)),
    )
    st.plotly_chart(fig_q, use_container_width=True)

    # Legend
    leg = st.columns(4)
    colors_l = (["#3b82f6","#f59e0b","#22c55e","#ef4444"] if not dark
                else ["#60a5fa","#fbbf24","#4ade80","#f87171"])
    for i, stage in enumerate(STAGE_ORDER):
        leg[i].markdown(f'<span style="color:{colors_l[i]}">■</span> **{stage}**', unsafe_allow_html=True)

    st.divider()

    # Heatmap
    section("Per-Call Coverage Heatmap")
    st.caption("✅ Asked & Answered · 🟡 Asked only · ⬜ Not covered")
    heatmap_rows = []
    for r in results:
        cid   = r.get("call_id", "N/A")
        cov   = r.get("sales_questions_coverage", {})
        score = r.get("call_score", 0)
        row   = {"Call": f"#{cid}  [{score}/10]"}
        for q in QUESTIONS:
            asked    = cov.get(q, {}).get("asked", False)
            answered = cov.get(q, {}).get("answered", False)
            row[q]   = "✅" if answered else ("🟡" if asked else "⬜")
        heatmap_rows.append(row)
    if heatmap_rows:
        st.dataframe(pd.DataFrame(heatmap_rows).set_index("Call"), use_container_width=True)

    st.divider()

    # Coaching
    section("Top Coaching Opportunities — Most Missed Questions")
    missed = sorted(QUESTIONS.items(), key=lambda x: q_asked[x[0]])
    c1, c2 = st.columns(2)
    for idx, (q, (stage, text)) in enumerate(missed[:6]):
        pct = round(q_asked[q] / len(results) * 100) if results else 0
        bar_c = ("#22c55e" if not dark else "#4ade80") if pct >= 60 else \
                ("#f59e0b" if not dark else "#fbbf24") if pct >= 30 else \
                ("#ef4444" if not dark else "#f87171")
        col = c1 if idx % 2 == 0 else c2
        with col:
            st.markdown(f"""
<div style="background:{SURFACE};border:1px solid {BORDER};border-radius:10px;
            padding:14px 16px;margin-bottom:10px">
  <div style="font-weight:600;font-size:0.88rem;margin-bottom:3px;color:{TEXT}">
    <span style="color:{bar_c}">{q}</span>
    &nbsp;<span style="color:{MUTED};font-size:0.72rem">{stage}</span>
  </div>
  <div style="font-size:0.8rem;color:{SUBTEXT};margin-bottom:8px">{text}</div>
  <div style="background:{BORDER};border-radius:6px;height:6px;overflow:hidden">
    <div style="background:{bar_c};width:{pct}%;height:100%"></div>
  </div>
  <div style="font-size:0.72rem;color:{MUTED};margin-top:4px">Asked in {pct}% of calls</div>
</div>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# PAGE 3 — CALL DETAILS
# ══════════════════════════════════════════════════════════════════════════════
elif page == "Call Details":
    st.markdown(f"<h2 style='color:{TEXT}'>Call Details</h2>", unsafe_allow_html=True)
    st.caption("Deep-dive analysis of individual calls.")

    call_options = {}
    for r in sorted(results, key=lambda x: -x.get("call_score", 0)):
        cid   = r.get("call_id", "N/A")
        score = r.get("call_score", 0)
        agent = r.get("agent_name", r.get("agent_id", "Unknown"))
        sent  = r.get("sentiment", "")
        icons = {"positive":"🟢","negative":"🔴","neutral":"🟡","mixed":"🟠"}
        call_options[f"{icons.get(sent,'⚪')} Call #{cid} — {agent} — Score {score}/10"] = r

    selected = st.selectbox("Select a call", list(call_options.keys()))
    r = call_options[selected]
    st.markdown("")

    score    = r.get("call_score", 0)
    sent     = r.get("sentiment", "neutral")
    outcome  = r.get("call_outcome", "—").replace("_", " ").title()
    stage    = r.get("sales_stage_reached", "—")
    duration = dur_str(r.get("call_duration"))
    coverage = r.get("questions_coverage_pct", 0)
    q_count  = r.get("questions_asked_count", 0)
    cust     = r.get("customer_sentiment", {})

    sc_bg, sc_fg, sc_bd = score_colors(score)

    # Score + metrics row
    sc_col, met_col = st.columns([1, 4])
    with sc_col:
        st.markdown(f"""
<div style="background:{sc_bg};border:1px solid {sc_bd};border-radius:14px;
            padding:24px 20px;text-align:center;height:152px;
            display:flex;flex-direction:column;align-items:center;justify-content:center">
  <div style="font-size:3rem;font-weight:800;color:{sc_fg};line-height:1">{score}</div>
  <div style="font-size:0.78rem;color:{sc_fg};opacity:0.6;margin-top:2px">out of 10</div>
  <div style="font-size:0.72rem;font-weight:700;color:{sc_fg};margin-top:8px;
    text-transform:uppercase;letter-spacing:0.06em">{score_label(score)}</div>
</div>
""", unsafe_allow_html=True)

    with met_col:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Sentiment",     sent.title())
        m2.metric("Outcome",       outcome)
        m3.metric("Stage Reached", stage)
        m4.metric("Duration",      duration)
        m5, m6, m7, m8 = st.columns(4)
        m5.metric("Questions",     f"{q_count} / 15")
        m6.metric("Coverage",      f"{coverage}%")
        m7.metric("Cust. End",     (cust.get("final","—")).title())
        m8.metric("Frustration",   "⚠️ Yes" if cust.get("frustration_detected") else "✅ None")

    st.markdown("")

    tab1, tab2, tab3, tab4 = st.tabs(["Summary", "Sales Questions", "Agent Performance", "Transcript"])

    with tab1:
        col_a, col_b = st.columns([3, 2])
        with col_a:
            st.markdown(f"**Summary**\n\n{r.get('summary','—')}")
            st.markdown("")
            st.markdown(f"**Coaching Notes**\n\n{r.get('coaching_notes','—')}")
            items = r.get("action_items", [])
            if items:
                st.markdown("")
                st.markdown("**Action Items**")
                for item in items:
                    st.markdown(f"- {item}")
        with col_b:
            st.markdown("**Flags**")
            flags = r.get("flags", {})
            flag_labels = {"escalation_risk":"Escalation Risk","compliance_concern":"Compliance Concern",
                           "upsell_opportunity":"Upsell Opportunity","churn_risk":"Churn Risk"}
            for k, label in flag_labels.items():
                if flags.get(k):
                    st.error(f"⚠️ {label}")
                else:
                    st.success(f"✅ {label} — Clear")
            kws = r.get("keywords", [])
            if kws:
                st.markdown("")
                st.markdown("**Keywords**")
                st.markdown("  ".join(f"`{k}`" for k in kws))

    with tab2:
        cov = r.get("sales_questions_coverage", {})
        stage_order_idx = {s: i for i, s in enumerate(STAGE_ORDER)}
        reached_idx = stage_order_idx.get(stage, -1)
        for s_idx, stg in enumerate(STAGE_ORDER):
            stage_qs = [(q, text) for q, (stg2, text) in QUESTIONS.items() if stg2 == stg]
            asked_in = sum(1 for q, _ in stage_qs if cov.get(q, {}).get("asked"))
            is_reached = s_idx <= reached_idx
            with st.expander(f"{'✅' if is_reached else '⬜'} {stg}  ({asked_in}/{len(stage_qs)} asked)", expanded=is_reached):
                for q, text in stage_qs:
                    q_d      = cov.get(q, {})
                    answered = q_d.get("answered", False)
                    asked_f  = q_d.get("asked", False)
                    notes    = q_d.get("notes", "")
                    icon     = "✅" if answered else ("🟡" if asked_f else "⬜")
                    st.markdown(f"{icon} **{q}:** {text}")
                    if notes:
                        st.caption(f"→ {notes}")

    with tab3:
        perf = r.get("agent_performance", {})
        if perf:
            left, right = st.columns(2)
            items_p = list(perf.items())
            for i, (k, v) in enumerate(items_p):
                col = left if i <= len(items_p)//2 else right
                bar_c = ("#22c55e" if not dark else "#4ade80") if v >= 7 else \
                        ("#f59e0b" if not dark else "#fbbf24") if v >= 5 else \
                        ("#ef4444" if not dark else "#f87171")
                col.markdown(f"""
<div style="margin-bottom:14px">
  <div style="display:flex;justify-content:space-between;font-size:0.84rem;margin-bottom:5px;color:{TEXT}">
    <span>{k.replace('_',' ').title()}</span>
    <span style="color:{bar_c};font-weight:700">{v}/10</span>
  </div>
  <div style="background:{BORDER};border-radius:6px;height:8px;overflow:hidden">
    <div style="background:{bar_c};width:{v*10}%;height:100%;border-radius:6px"></div>
  </div>
</div>
""", unsafe_allow_html=True)
        if cust:
            st.divider()
            st.markdown("**Customer Sentiment Journey**")
            j1, j2, j3 = st.columns(3)
            j1.metric("Start of Call", cust.get("initial","—").title())
            j2.metric("End of Call",   cust.get("final","—").title())
            j3.metric("Frustration",   "⚠️ Detected" if cust.get("frustration_detected") else "✅ None")

    with tab4:
        transcript = r.get("transcript_formatted") or r.get("transcript_raw", "")
        if transcript:
            st.text_area("Full Transcript", transcript, height=500)
        else:
            st.info("Transcript not saved. Re-run analysis to include it.")
