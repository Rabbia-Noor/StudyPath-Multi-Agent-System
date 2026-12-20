"""StudyPath visual theme — injects a full web-application stylesheet into Streamlit.

Palette taken from the supplied swatch strip:

    #041420  deep ink        text, sidebar, hero base
    #042631  deep teal       hero mid, rail bottom
    #4b7273  slate teal      brand / primary actions
    #86b9b1  sage            accent, highlights, active marker
    #cfd6d6  pale grey       muted surfaces, borders, hairlines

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
  /* ---- palette (from the swatch strip) ---- */
  --sp-ink-deep: #041420;
  --sp-ink-teal: #042631;
  --sp-slate: #4b7273;
  --sp-sage: #86b9b1;
  --sp-pale: #cfd6d6;

  /* ---- semantic tokens ---- */
  --sp-bg: #eef2f1;
  --sp-surface: #ffffff;
  --sp-ink: #041420;
  --sp-ink-2: #3c5457;
  --sp-ink-3: #7d9492;
  --sp-line: #dbe3e1;
  --sp-line-2: #e8eeec;

  --sp-brand: #4b7273;
  --sp-brand-2: #6a9793;
  --sp-brand-soft: #e6efee;

  --sp-green: #2f7d63;
  --sp-green-soft: #e2f0ea;
  --sp-amber: #8a6420;
  --sp-amber-soft: #f8efd9;
  --sp-red: #a23b32;
  --sp-red-soft: #f7e6e3;
  --sp-purple: #40606b;
  --sp-purple-soft: #e4edf0;

  --sp-radius: 14px;
  --sp-shadow: 0 1px 2px rgba(4,20,32,.05), 0 8px 24px -12px rgba(4,20,32,.18);
}}

/* ---------- chrome ---------- */
html, body, [class*="css"], .stApp {{ font-family: {FONT}; }}
.stApp {{
  background:
    radial-gradient(900px 480px at 100% -10%, rgba(134,185,177,.16), transparent 62%),
    radial-gradient(760px 420px at -10% 0%, rgba(75,114,115,.10), transparent 62%),
    var(--sp-bg);
  color: var(--sp-ink);
}}
[data-testid="stHeader"] {{ background: transparent; height: 0; }}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stMainMenu"],
[data-testid="stAppDeployButton"], .stAppDeployButton {{ display: none !important; }}
.block-container {{ padding: 1.6rem 2.2rem 4rem; max-width: 1500px; }}
footer, #MainMenu {{ visibility: hidden; }}
/* the scroll-to-top helper is a 1px iframe; keep it out of the layout */
.st-key-sp_scroll_top {{ display: none !important; }}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #041420 0%, #042631 60%, #0a3a40 100%);
  border-right: 1px solid rgba(255,255,255,.06);
}}
[data-testid="stSidebar"] > div:first-child {{ padding-top: 1.1rem; }}
[data-testid="stSidebar"] * {{ color: #b9cbc9; }}
[data-testid="stSidebar"] .sp-brand {{ padding: 0 1rem 1rem; }}
[data-testid="stSidebar"] .sp-brand-name {{
  font-size: 1.28rem; font-weight: 750; color: #fff; letter-spacing: -.02em;
  display: flex; align-items: center; gap: .55rem;
}}
[data-testid="stSidebar"] .sp-brand-mark {{
  width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center;
  background: linear-gradient(135deg, #86b9b1, #4b7273); color: #041420; font-size: .95rem;
  font-weight: 800; box-shadow: 0 6px 18px -6px rgba(134,185,177,.7);
}}
[data-testid="stSidebar"] .sp-brand-sub {{
  font-size: .7rem; color: #5f7d7e; letter-spacing: .1em; text-transform: uppercase;
  margin: .3rem 0 0 2.5rem;
}}
.sp-nav-group {{
  font-size: .63rem; letter-spacing: .13em; text-transform: uppercase; color: #4e6b6c;
  padding: .9rem 1.5rem .35rem; font-weight: 700; margin: 0;
}}

/* sidebar nav = real st.button widgets, keyed nav_* (see streamlit_app.py) */
[data-testid="stSidebar"] [class*="st-key-nav_"] {{ margin: 0; padding: 0 .65rem 2px; }}
[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button {{
  width: 100%; justify-content: flex-start; text-align: left; gap: .65rem;
  background: transparent !important; border: 1px solid transparent !important;
  border-radius: 10px; color: #b9cbc9 !important; font-size: .865rem; font-weight: 500;
  padding: .5rem .85rem; box-shadow: none !important; min-height: 0; transition: all .12s;
}}
[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button:hover {{
  background: rgba(134,185,177,.12) !important; color: #fff !important;
}}
[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button[kind="primary"] {{
  background: linear-gradient(90deg, rgba(134,185,177,.28), rgba(134,185,177,.05)) !important;
  border: 1px solid rgba(134,185,177,.42) !important; color: #fff !important; font-weight: 650;
  box-shadow: inset 3px 0 0 #86b9b1 !important;
}}
[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button > div {{ justify-content: flex-start !important; width: 100%; }}
[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button p {{ font-size: .865rem; font-weight: inherit; text-align: left; }}
[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button span {{ justify-content: flex-start !important; }}
[data-testid="stSidebar"] [class*="st-key-nav_signout"] {{ padding-top: 1.1rem; }}
.sp-side-gap {{ height: 1.1rem; }}

.sp-side-foot {{
  padding: .9rem 1.2rem; border-top: 1px solid rgba(255,255,255,.06);
  font-size: .72rem; color: #5f7d7e; line-height: 1.5;
}}
[data-testid="stSidebar"] .stButton > button {{
  background: rgba(255,255,255,.06); color: #dbe7e5 !important;
  border: 1px solid rgba(255,255,255,.12); border-radius: 10px; font-size: .8rem;
  width: 100%; padding: .42rem .8rem; font-weight: 550;
}}
[data-testid="stSidebar"] .stButton > button:hover {{
  background: rgba(134,185,177,.18); border-color: rgba(134,185,177,.4);
}}

/* ---------- typography ---------- */
h1, h2, h3, h4 {{ color: var(--sp-ink); letter-spacing: -.022em; }}
.sp-h1 {{ font-size: 1.72rem; font-weight: 750; margin: 0 0 .15rem; color: var(--sp-ink); }}
.sp-h2 {{ font-size: 1.12rem; font-weight: 700; margin: 1.4rem 0 .6rem; color: var(--sp-ink); }}
.sp-sub {{ color: var(--sp-ink-2); font-size: .9rem; margin: 0 0 1.1rem; }}
.sp-eyebrow {{
  font-size: .68rem; font-weight: 750; letter-spacing: .12em; text-transform: uppercase;
  color: var(--sp-slate); margin: 0 0 .35rem;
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
.sp-stat-value-sm {{ font-size: 1.08rem; font-weight: 700; letter-spacing: -.005em; }}
.sp-stat-hint {{ font-size: .76rem; color: var(--sp-ink-2); margin-top: .3rem; }}

/* ---------- info banner ---------- */
.sp-banner {{
  border-radius: 12px; padding: .85rem 1rem; font-size: .84rem; line-height: 1.55;
  border: 1px solid var(--sp-line); background: var(--sp-surface); color: var(--sp-ink-2);
}}
.sp-banner b {{ color: var(--sp-ink); }}
.sp-banner.info {{ background: var(--sp-brand-soft); border-color: #cde0dd; color: #2c4a4c; }}
.sp-banner.warn {{ background: var(--sp-amber-soft); border-color: #ecd9ab; color: #6d5019; }}

/* ---------- pills / badges ---------- */
.sp-pill {{
  display: inline-flex; align-items: center; gap: .3rem; padding: .2rem .6rem; border-radius: 99px;
  font-size: .72rem; font-weight: 700; letter-spacing: .01em; white-space: nowrap;
}}
.sp-pill.green {{ background: var(--sp-green-soft); color: var(--sp-green); }}
.sp-pill.amber {{ background: var(--sp-amber-soft); color: var(--sp-amber); }}
.sp-pill.red {{ background: var(--sp-red-soft); color: var(--sp-red); }}
.sp-pill.purple {{ background: var(--sp-purple-soft); color: var(--sp-purple); }}
.sp-pill.grey {{ background: #e7edec; color: var(--sp-ink-2); }}
.sp-pill.brand {{ background: var(--sp-brand-soft); color: var(--sp-brand); }}

/* ---------- progress ---------- */
.sp-bar {{ height: 7px; background: #e3eae9; border-radius: 99px; overflow: hidden; }}
.sp-bar > span {{
  display: block; height: 100%; border-radius: 99px;
  background: linear-gradient(90deg, var(--sp-slate), var(--sp-sage));
}}
.sp-bar.green > span {{ background: linear-gradient(90deg, #2f7d63, #5fb497); }}

/* ---------- lists ---------- */
.sp-row {{
  display: flex; align-items: center; gap: .7rem; padding: .6rem 0;
  border-bottom: 1px solid var(--sp-line-2); font-size: .875rem; color: var(--sp-ink);
}}
.sp-row:last-child {{ border-bottom: none; }}
.sp-row .grow {{ flex: 1; min-width: 0; }}
.sp-row .truncate {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}

/* ---------- hero (deep navy → teal, sage glow) ---------- */
.sp-hero {{
  background: linear-gradient(135deg, #041420 0%, #042631 48%, #1c5157 100%);
  border-radius: 20px; padding: 2.1rem 2.2rem; color: #fff; margin-bottom: 1.2rem;
  position: relative; overflow: hidden; box-shadow: 0 22px 46px -30px rgba(4,20,32,.85);
}}
.sp-hero::after {{
  content: ""; position: absolute; right: -80px; top: -110px; width: 320px; height: 320px;
  background: radial-gradient(circle, rgba(134,185,177,.42), transparent 65%); border-radius: 50%;
}}
.sp-hero::before {{
  content: ""; position: absolute; left: -70px; bottom: -150px; width: 260px; height: 260px;
  background: radial-gradient(circle, rgba(75,114,115,.45), transparent 65%); border-radius: 50%;
}}
.sp-hero > * {{ position: relative; z-index: 1; }}
.sp-hero h1 {{ color: #fff; font-size: 1.95rem; margin: 0 0 .5rem; font-weight: 760; line-height: 1.15; }}
.sp-hero p {{ color: #bcd3d0; font-size: .97rem; max-width: 620px; margin: 0; line-height: 1.6; }}
.sp-hero .sp-hero-tags {{ display: flex; gap: .5rem; margin-top: 1.1rem; flex-wrap: wrap; }}
.sp-hero .sp-hero-tags span {{
  background: rgba(134,185,177,.16); border: 1px solid rgba(134,185,177,.32);
  padding: .25rem .65rem; border-radius: 99px; font-size: .76rem; color: #dcefed;
}}
.sp-hero .sp-eyebrow {{ color: var(--sp-sage); }}

/* ---------- streamlit widgets ---------- */
.stButton > button {{
  border-radius: 10px; font-weight: 620; font-size: .86rem; padding: .48rem 1.05rem;
  border: 1px solid var(--sp-line); background: #fff; color: var(--sp-ink);
  transition: all .12s; box-shadow: 0 1px 2px rgba(4,20,32,.04);
}}
.stButton > button:hover {{ border-color: var(--sp-sage); color: var(--sp-brand); background: #f6faf9; }}
.stButton > button[kind="primary"] {{
  background: linear-gradient(135deg, var(--sp-brand), var(--sp-brand-2));
  border: none; color: #fff; box-shadow: 0 8px 20px -10px rgba(75,114,115,.85);
}}
.stButton > button[kind="primary"]:hover {{ filter: brightness(1.08); color: #fff; }}
/* Form submit buttons render as kind="primaryFormSubmit" -- a different class
   from .stButton > button, so they kept Streamlit's default colour. */
button[kind="primaryFormSubmit"], button[kind="secondaryFormSubmit"],
[data-testid="stBaseButton-primaryFormSubmit"], [data-testid="stBaseButton-secondaryFormSubmit"] {{
  border-radius: 10px; font-weight: 640; font-size: .88rem; border: none;
  transition: all .12s; box-shadow: 0 8px 20px -10px rgba(75,114,115,.85);
}}
button[kind="primaryFormSubmit"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background: linear-gradient(135deg, var(--sp-brand), var(--sp-brand-2)) !important;
  color: #fff !important;
}}
button[kind="primaryFormSubmit"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{
  filter: brightness(1.08); color: #fff !important;
}}
button[kind="secondaryFormSubmit"], [data-testid="stBaseButton-secondaryFormSubmit"] {{
  background: #fff !important; color: var(--sp-ink) !important; border: 1px solid var(--sp-line) !important;
  box-shadow: 0 1px 2px rgba(4,20,32,.04);
}}
button[kind="secondaryFormSubmit"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {{
  border-color: var(--sp-sage) !important; color: var(--sp-brand) !important; background: #f6faf9 !important;
}}
button:focus-visible, [role="tab"]:focus-visible {{ outline: 2px solid var(--sp-sage); outline-offset: 2px; }}
.stDownloadButton > button {{ border-radius: 10px; font-size: .84rem; }}
[data-testid="stForm"] {{
  background: var(--sp-surface); border: 1px solid var(--sp-line);
  border-radius: var(--sp-radius); padding: 1.2rem; box-shadow: var(--sp-shadow);
}}
.stTextInput input, .stNumberInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div,
.stMultiSelect div[data-baseweb="select"] > div {{
  border-radius: 9px !important; border-color: var(--sp-line) !important; font-size: .88rem !important;
  background: #fbfdfd !important;
}}
.stTextArea textarea {{ line-height: 1.55; }}
.stTextInput input:focus, .stTextArea textarea:focus {{ border-color: var(--sp-slate) !important; }}
[data-testid="stExpander"] {{
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: var(--sp-radius);
  box-shadow: var(--sp-shadow); overflow: hidden;
}}
[data-testid="stExpander"] summary {{ font-weight: 620; font-size: .9rem; padding: .75rem 1rem; }}
[data-testid="stTabs"] button {{ font-weight: 620; font-size: .87rem; }}
[data-testid="stTabs"] [aria-selected="true"] {{ color: var(--sp-brand) !important; }}
/* BaseWeb draws the active-tab underline with a highlight bar (and older builds
   with a border on the button). Both must be branded or the accent falls back
   to the framework default. */
[data-testid="stTabs"] [data-baseweb="tab-highlight"],
[data-baseweb="tab-highlight"] {{ background: var(--sp-brand) !important; background-color: var(--sp-brand) !important; }}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{ border-bottom-color: var(--sp-brand) !important; }}
[data-testid="stTabs"] [data-baseweb="tab-list"] {{ gap: .2rem; }}
[data-testid="stTabs"] [data-baseweb="tab"] {{ color: var(--sp-muted); }}
[data-testid="stTabs"] [data-baseweb="tab"]:hover {{ color: var(--sp-ink); }}
.stAlert {{ border-radius: 11px; font-size: .86rem; }}
hr {{ border-color: var(--sp-line); margin: 1.1rem 0; }}
::-webkit-scrollbar {{ width: 9px; height: 9px; }}
::-webkit-scrollbar-thumb {{ background: var(--sp-pale); border-radius: 99px; }}
::-webkit-scrollbar-track {{ background: transparent; }}

/* ---------- step indicator ---------- */
.sp-steps {{ display: flex; gap: .45rem; margin: 0 0 1.3rem; }}
.sp-step {{
  flex: 1; padding: .5rem .6rem; border-radius: 10px; background: #fff;
  border: 1px solid var(--sp-line); font-size: .74rem; color: var(--sp-ink-3); font-weight: 650;
  text-align: center;
}}
.sp-step.on {{ background: var(--sp-brand-soft); border-color: var(--sp-sage); color: var(--sp-brand); }}
.sp-step.done {{ background: var(--sp-green-soft); border-color: #bfe0d2; color: var(--sp-green); }}

</style>
"""


def inject() -> None:
    """Inject the app stylesheet, then the public first-page stylesheet.

    The landing styles live in `theme_landing.py` and are scoped under
    `.st-key-lp` (the container used by `render_landing()`), so they can never
    bleed into the signed-in workspace.
    """
    from app.frontend.theme_landing import LANDING_CSS

    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(LANDING_CSS, unsafe_allow_html=True)
