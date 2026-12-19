"""StudyPath visual theme — injects a full web-application stylesheet into Streamlit.

System font stack only (no external fonts or CDNs) so the app renders identically
offline and inside sandboxed previews.
"""
from __future__ import annotations

import streamlit as st

FONT = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, "
        "'Noto Sans', sans-serif")
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

CSS = f"""
<style>
:root {{
  --sp-bg: #f5f6fa;
  --sp-surface: #ffffff;
  --sp-ink: #0f172a;
  --sp-ink-2: #475569;
  --sp-ink-3: #94a3b8;
  --sp-line: #e6e8f0;
  --sp-brand: #4f46e5;
  --sp-brand-2: #7c6cf5;
  --sp-brand-soft: #eef0ff;
  --sp-green: #0f9d6e;
  --sp-green-soft: #e6f7f1;
  --sp-amber: #b7791f;
  --sp-amber-soft: #fef4e2;
  --sp-red: #c0392b;
  --sp-red-soft: #fdecea;
  --sp-purple: #6d28d9;
  --sp-purple-soft: #f2ecff;
  --sp-radius: 14px;
  --sp-shadow: 0 1px 2px rgba(15,23,42,.04), 0 8px 24px -12px rgba(15,23,42,.14);
}}

/* ---------- chrome ---------- */
html, body, [class*="css"], .stApp {{ font-family: {FONT}; }}
.stApp {{ background: var(--sp-bg); }}
[data-testid="stHeader"] {{ background: transparent; height: 0; }}
[data-testid="stToolbar"] {{ right: 1rem; }}
.block-container {{ padding: 1.6rem 2.2rem 4rem; max-width: 1500px; }}
footer, #MainMenu {{ visibility: hidden; }}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #0f172a 0%, #131a33 60%, #161d3a 100%);
  border-right: 1px solid rgba(255,255,255,.06);
}}
[data-testid="stSidebar"] > div:first-child {{ padding-top: 1.1rem; }}
[data-testid="stSidebar"] * {{ color: #cbd5e1; }}
[data-testid="stSidebar"] .sp-brand {{ padding: 0 1rem 1rem; }}
[data-testid="stSidebar"] .sp-brand-name {{
  font-size: 1.28rem; font-weight: 750; color: #fff; letter-spacing: -.02em;
  display: flex; align-items: center; gap: .55rem;
}}
[data-testid="stSidebar"] .sp-brand-mark {{
  width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center;
  background: linear-gradient(135deg, #6366f1, #a78bfa); color: #fff; font-size: .95rem;
  font-weight: 800; box-shadow: 0 6px 18px -6px rgba(99,102,241,.9);
}}
[data-testid="stSidebar"] .sp-brand-sub {{
  font-size: .7rem; color: #64748b; letter-spacing: .1em; text-transform: uppercase;
  margin: .3rem 0 0 2.5rem;
}}
.sp-nav {{ display: flex; flex-direction: column; gap: 2px; padding: .4rem .6rem 1rem; }}
.sp-nav-group {{
  font-size: .63rem; letter-spacing: .13em; text-transform: uppercase; color: #475569;
  padding: .85rem .8rem .3rem; font-weight: 700; margin: 0;
}}
.sp-nav a {{
  display: flex; align-items: center; gap: .65rem; padding: .55rem .8rem; border-radius: 10px;
  color: #cbd5e1 !important; text-decoration: none !important; font-size: .875rem;
  font-weight: 500; transition: background .12s, color .12s; border: 1px solid transparent;
}}
.sp-nav a:hover {{ background: rgba(255,255,255,.06); color: #fff !important; }}
.sp-nav a.active {{
  background: linear-gradient(90deg, rgba(99,102,241,.28), rgba(99,102,241,.08));
  color: #fff !important; font-weight: 650; border-color: rgba(129,140,248,.35);
}}
.sp-nav a .ico {{ width: 18px; text-align: center; font-size: .92rem; opacity: .95; }}
.sp-nav a .pill {{
  margin-left: auto; background: rgba(99,102,241,.35); color: #e0e7ff !important;
  font-size: .66rem; padding: .05rem .4rem; border-radius: 99px; font-weight: 700;
}}
.sp-side-foot {{
  padding: .9rem 1.2rem; border-top: 1px solid rgba(255,255,255,.06);
  font-size: .72rem; color: #64748b; line-height: 1.5;
}}
[data-testid="stSidebar"] .stButton > button {{
  background: rgba(255,255,255,.06); color: #e2e8f0 !important;
  border: 1px solid rgba(255,255,255,.1); border-radius: 10px; font-size: .8rem;
  width: 100%; padding: .42rem .8rem; font-weight: 550;
}}
[data-testid="stSidebar"] .stButton > button:hover {{
  background: rgba(255,255,255,.12); border-color: rgba(255,255,255,.2);
}}

/* ---------- typography ---------- */
h1, h2, h3, h4 {{ color: var(--sp-ink); letter-spacing: -.022em; }}
.sp-h1 {{ font-size: 1.72rem; font-weight: 750; margin: 0 0 .15rem; color: var(--sp-ink); }}
.sp-h2 {{ font-size: 1.12rem; font-weight: 700; margin: 1.4rem 0 .6rem; color: var(--sp-ink); }}
.sp-sub {{ color: var(--sp-ink-2); font-size: .9rem; margin: 0 0 1.1rem; }}
.sp-eyebrow {{
  font-size: .68rem; font-weight: 750; letter-spacing: .12em; text-transform: uppercase;
  color: var(--sp-brand); margin: 0 0 .35rem;
}}
.sp-muted {{ color: var(--sp-ink-3); font-size: .8rem; }}
.sp-mono {{ font-family: {MONO}; font-size: .78rem; }}

/* ---------- cards ---------- */
.sp-card {{
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: var(--sp-radius);
  box-shadow: var(--sp-shadow); padding: 1.15rem 1.25rem; margin-bottom: .85rem;
}}
.sp-card-tight {{ padding: .85rem 1rem; }}
.sp-card-head {{ display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; }}
.sp-card-title {{ font-size: 1.02rem; font-weight: 700; color: var(--sp-ink); margin: 0; }}
.sp-card-uni {{ font-size: .84rem; color: var(--sp-ink-2); margin: .2rem 0 0; }}
.sp-stat {{
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: var(--sp-radius);
  padding: 1rem 1.15rem; box-shadow: var(--sp-shadow); height: 100%;
}}
.sp-stat-label {{
  font-size: .7rem; letter-spacing: .09em; text-transform: uppercase; color: var(--sp-ink-3);
  font-weight: 700; margin: 0 0 .35rem;
}}
.sp-stat-value {{ font-size: 1.72rem; font-weight: 760; color: var(--sp-ink); line-height: 1.1; }}
.sp-stat-hint {{ font-size: .76rem; color: var(--sp-ink-2); margin-top: .3rem; }}

/* ---------- pills / badges ---------- */
.sp-pill {{
  display: inline-flex; align-items: center; gap: .3rem; padding: .2rem .6rem; border-radius: 99px;
  font-size: .72rem; font-weight: 700; letter-spacing: .01em; white-space: nowrap;
}}
.sp-pill.green {{ background: var(--sp-green-soft); color: var(--sp-green); }}
.sp-pill.amber {{ background: var(--sp-amber-soft); color: var(--sp-amber); }}
.sp-pill.red {{ background: var(--sp-red-soft); color: var(--sp-red); }}
.sp-pill.purple {{ background: var(--sp-purple-soft); color: var(--sp-purple); }}
.sp-pill.grey {{ background: #eef1f6; color: var(--sp-ink-2); }}
.sp-pill.brand {{ background: var(--sp-brand-soft); color: var(--sp-brand); }}

/* ---------- progress ---------- */
.sp-bar {{ height: 7px; background: #eef1f6; border-radius: 99px; overflow: hidden; }}
.sp-bar > span {{
  display: block; height: 100%; border-radius: 99px;
  background: linear-gradient(90deg, var(--sp-brand), var(--sp-brand-2));
}}
.sp-bar.green > span {{ background: linear-gradient(90deg, #10b981, #34d399); }}

/* ---------- lists ---------- */
.sp-row {{
  display: flex; align-items: center; gap: .7rem; padding: .6rem 0;
  border-bottom: 1px solid var(--sp-line); font-size: .875rem; color: var(--sp-ink);
}}
.sp-row:last-child {{ border-bottom: none; }}
.sp-row .grow {{ flex: 1; min-width: 0; }}
.sp-row .truncate {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}

/* ---------- hero ---------- */
.sp-hero {{
  background: linear-gradient(135deg, #1e1b4b 0%, #312e81 45%, #4f46e5 100%);
  border-radius: 20px; padding: 2.1rem 2.2rem; color: #fff; margin-bottom: 1.2rem;
  position: relative; overflow: hidden;
}}
.sp-hero::after {{
  content: ""; position: absolute; right: -80px; top: -110px; width: 320px; height: 320px;
  background: radial-gradient(circle, rgba(167,139,250,.55), transparent 65%); border-radius: 50%;
}}
.sp-hero h1 {{ color: #fff; font-size: 1.95rem; margin: 0 0 .5rem; font-weight: 760; }}
.sp-hero p {{ color: #c7d2fe; font-size: .97rem; max-width: 620px; margin: 0; line-height: 1.6; }}
.sp-hero .sp-hero-tags {{ display: flex; gap: .5rem; margin-top: 1.1rem; flex-wrap: wrap; }}
.sp-hero .sp-hero-tags span {{
  background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.2);
  padding: .25rem .65rem; border-radius: 99px; font-size: .76rem; color: #e0e7ff;
}}

/* ---------- streamlit widgets ---------- */
.stButton > button {{
  border-radius: 10px; font-weight: 620; font-size: .86rem; padding: .48rem 1.05rem;
  border: 1px solid var(--sp-line); background: #fff; color: var(--sp-ink);
  transition: all .12s; box-shadow: 0 1px 2px rgba(15,23,42,.04);
}}
.stButton > button:hover {{ border-color: #c7cbf5; color: var(--sp-brand); background: #fbfbff; }}
.stButton > button[kind="primary"] {{
  background: linear-gradient(135deg, var(--sp-brand), var(--sp-brand-2));
  border: none; color: #fff; box-shadow: 0 8px 20px -10px rgba(79,70,229,.9);
}}
.stButton > button[kind="primary"]:hover {{ filter: brightness(1.07); color: #fff; }}
.stDownloadButton > button {{ border-radius: 10px; font-size: .84rem; }}
[data-testid="stForm"] {{
  background: var(--sp-surface); border: 1px solid var(--sp-line);
  border-radius: var(--sp-radius); padding: 1.2rem; box-shadow: var(--sp-shadow);
}}
.stTextInput input, .stNumberInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div,
.stMultiSelect div[data-baseweb="select"] > div {{
  border-radius: 9px !important; border-color: var(--sp-line) !important; font-size: .88rem !important;
  background: #fcfcfe !important;
}}
.stTextArea textarea {{ line-height: 1.55; }}
.stTextInput input:focus, .stTextArea textarea:focus {{ border-color: var(--sp-brand) !important; }}
[data-testid="stExpander"] {{
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: var(--sp-radius);
  box-shadow: var(--sp-shadow); overflow: hidden;
}}
[data-testid="stExpander"] summary {{ font-weight: 620; font-size: .9rem; padding: .75rem 1rem; }}
[data-testid="stTabs"] button {{ font-weight: 620; font-size: .87rem; }}
[data-testid="stTabs"] [aria-selected="true"] {{ color: var(--sp-brand) !important; }}
.stAlert {{ border-radius: 11px; font-size: .86rem; }}
hr {{ border-color: var(--sp-line); margin: 1.1rem 0; }}
::-webkit-scrollbar {{ width: 9px; height: 9px; }}
::-webkit-scrollbar-thumb {{ background: #cbd5e1; border-radius: 99px; }}
::-webkit-scrollbar-track {{ background: transparent; }}

/* ---------- step indicator ---------- */
.sp-steps {{ display: flex; gap: .45rem; margin: 0 0 1.3rem; }}
.sp-step {{
  flex: 1; padding: .5rem .6rem; border-radius: 10px; background: #fff;
  border: 1px solid var(--sp-line); font-size: .74rem; color: var(--sp-ink-3); font-weight: 650;
  text-align: center;
}}
.sp-step.on {{ background: var(--sp-brand-soft); border-color: #c7cbf5; color: var(--sp-brand); }}
.sp-step.done {{ background: var(--sp-green-soft); border-color: #bfe8d8; color: var(--sp-green); }}

/* ---------- auth screen ---------- */
.sp-auth {{ max-width: 980px; margin: 3vh auto 0; }}
.sp-auth-badge {{
  display: inline-flex; align-items: center; gap: .5rem; background: var(--sp-brand-soft);
  color: var(--sp-brand); padding: .3rem .75rem; border-radius: 99px; font-size: .75rem;
  font-weight: 700; margin-bottom: 1rem;
}}
.sp-feature {{ display: flex; gap: .8rem; padding: .55rem 0; }}
.sp-feature .ic {{
  width: 32px; height: 32px; border-radius: 9px; background: var(--sp-brand-soft);
  color: var(--sp-brand); display: grid; place-items: center; font-size: .95rem; flex: none;
}}
.sp-feature b {{ display: block; font-size: .88rem; color: var(--sp-ink); }}
.sp-feature span {{ font-size: .8rem; color: var(--sp-ink-2); line-height: 1.45; }}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
