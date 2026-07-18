"""Visual theme for the Streamlit UI — dark operations-platform look.

Pure presentation: CSS plus small HTML builders (header, chips, KPI cards, status
pills, stage stepper). No pipeline logic lives here; app.py composes these around
the same state files the CLI writes.
"""
from __future__ import annotations

# tone -> (text colour, translucent background) for pills, chips and KPI accents
TONES = {
    "blue":   ("#4da3ff", "rgba(77,163,255,.12)"),
    "cyan":   ("#39d0ee", "rgba(57,208,238,.12)"),
    "green":  ("#3ddc84", "rgba(61,220,132,.12)"),
    "amber":  ("#ffb03a", "rgba(255,176,58,.14)"),
    "red":    ("#ff6b5e", "rgba(255,107,94,.14)"),
    "violet": ("#b18cff", "rgba(177,140,255,.14)"),
    "muted":  ("#8ea0b8", "rgba(142,160,184,.12)"),
}

# Map pipeline statuses to pill tones so every view colours them identically.
STATUS_TONES = {
    "passed": "green", "needs_refine": "amber", "exhausted": "red",
    "critic_parse_failure": "red", "pending": "muted",
    "grounded": "green", "partially_grounded": "amber", "ungrounded": "red",
    "happy": "green", "unhappy": "amber", "edge": "violet",
    "functional": "blue", "technical": "cyan", "regulatory": "violet",
}

CSS = """
<style>
.stApp { background: radial-gradient(1200px 600px at 20% -10%, #12234a 0%, #0b1220 55%) fixed; }
[data-testid="stSidebar"] {
    background: #0a1526; border-right: 1px solid rgba(255,255,255,.07); }
[data-testid="stSidebar"] .stButton > button { text-align: left; justify-content: flex-start; }
.stButton > button {
    border-radius: 10px; border: 1px solid rgba(255,255,255,.12);
    background: rgba(255,255,255,.04); }
.stButton > button[kind="primary"], .stButton > button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(90deg, #1f8fff, #2456e6); border: 0; }
[data-testid="stMetric"] {
    background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.08);
    border-radius: 14px; padding: 14px 16px; }
[data-testid="stExpander"] details {
    background: rgba(255,255,255,.02); border: 1px solid rgba(255,255,255,.07);
    border-radius: 12px; }
.stTabs [data-baseweb="tab-list"] { gap: 6px; }
.stTabs [data-baseweb="tab"] {
    background: rgba(255,255,255,.03); border-radius: 10px 10px 0 0;
    padding: 6px 14px; }

.rt-eyebrow { letter-spacing: .18em; font-size: .72rem; font-weight: 700;
    color: #8ea0b8; text-transform: uppercase; margin-bottom: .15rem; }
.rt-title { font-family: Georgia, 'Times New Roman', serif; font-size: 2.1rem;
    font-weight: 700; color: #f2f6fd; line-height: 1.15; margin: 0 0 .2rem 0; }
.rt-sub { color: #9fb0c8; font-size: .95rem; margin-bottom: .75rem; }

.rt-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 10px 0; }
.rt-chip { font-size: .74rem; font-weight: 600; color: #c7d3e6;
    background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.10);
    border-radius: 999px; padding: 4px 12px; }
.rt-chip b { color: #f2f6fd; font-weight: 700; }

.rt-pill { display: inline-block; font-size: .72rem; font-weight: 700;
    letter-spacing: .04em; text-transform: uppercase;
    border-radius: 999px; padding: 3px 10px; border: 1px solid; }

.rt-kpis { display: flex; flex-wrap: wrap; gap: 12px; margin: 6px 0 14px 0; }
.rt-kpi { flex: 1 1 150px; min-width: 150px;
    background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.08);
    border-radius: 14px; padding: 14px 16px; }
.rt-kpi-label { font-size: .7rem; font-weight: 700; letter-spacing: .12em;
    text-transform: uppercase; color: #8ea0b8; margin-bottom: 6px; }
.rt-kpi-value { font-size: 1.75rem; font-weight: 800; line-height: 1; }
.rt-kpi-sub { font-size: .74rem; color: #8ea0b8; margin-top: 6px; }

.rt-steps { display: flex; flex-wrap: wrap; gap: 10px; margin: 4px 0 16px 0; }
.rt-step { flex: 1 1 180px; min-width: 180px; border-radius: 14px; padding: 12px 14px;
    background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.08); }
.rt-step-title { font-weight: 700; font-size: .92rem; color: #dfe8f5; }
.rt-step-sub { font-size: .76rem; color: #8ea0b8; margin-top: 3px; }
.rt-step.active { background: linear-gradient(135deg, #1f8fff22, #2456e63a);
    border-color: #1f8fff; box-shadow: 0 0 18px rgba(31,143,255,.25); }
.rt-step.active .rt-step-title { color: #eaf4ff; }
.rt-step.done { border-color: rgba(61,220,132,.45); }
.rt-step.done .rt-step-title { color: #b9f4d4; }
</style>
"""


def pill(text: str, tone: str = "muted") -> str:
    fg, bg = TONES.get(tone, TONES["muted"])
    return (f'<span class="rt-pill" style="color:{fg};background:{bg};'
            f'border-color:{fg}55">{text}</span>')


def status_pill(status: str) -> str:
    return pill(str(status).replace("_", " "), STATUS_TONES.get(status, "muted"))


def chips(items: list[tuple[str, str]]) -> str:
    inner = "".join(f'<span class="rt-chip">{label}: <b>{value}</b></span>'
                    for label, value in items)
    return f'<div class="rt-chips">{inner}</div>'


def page_header(eyebrow: str, title: str, subtitle: str) -> str:
    return (f'<div class="rt-eyebrow">{eyebrow}</div>'
            f'<div class="rt-title">{title}</div>'
            f'<div class="rt-sub">{subtitle}</div>')


def kpi(label: str, value: str, tone: str = "blue", sub: str = "") -> str:
    fg, _ = TONES.get(tone, TONES["blue"])
    sub_html = f'<div class="rt-kpi-sub">{sub}</div>' if sub else ""
    return (f'<div class="rt-kpi"><div class="rt-kpi-label">{label}</div>'
            f'<div class="rt-kpi-value" style="color:{fg}">{value}</div>{sub_html}</div>')


def kpi_row(cards: list[str]) -> str:
    return f'<div class="rt-kpis">{"".join(cards)}</div>'


def stepper(stages: list[tuple[str, str, str]]) -> str:
    """stages: (title, sub, state) with state in done|active|pending."""
    cells = "".join(
        f'<div class="rt-step {state if state in ("done", "active") else ""}">'
        f'<div class="rt-step-title">{"&#10003; " if state == "done" else ""}{title}</div>'
        f'<div class="rt-step-sub">{sub}</div></div>'
        for title, sub, state in stages)
    return f'<div class="rt-steps">{cells}</div>'
