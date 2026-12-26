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
/* Hide the toolbar chrome (menu, deploy) WITHOUT display:none on the toolbar itself.
   Newer Streamlit renders the "open sidebar" arrow inside the header/toolbar, so
   display:none on it made the arrow vanish and a collapsed sidebar could never be
   reopened. `visibility` can be switched back on for a child; `display` cannot. */
[data-testid="stToolbar"] {{ visibility: hidden; }}
[data-testid="stDecoration"], [data-testid="stMainMenu"],
[data-testid="stAppDeployButton"], .stAppDeployButton {{ display: none !important; }}

/* ---------- sidebar open / close controls ----------
   OPEN  : a labelled "Menu" button, so it is obvious it opens the navigation panel.
   CLOSE : a labelled "Hide menu" button inside the sidebar.
   (Selectors for both Streamlit generations are listed; Streamlit renamed them.) */
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] {{
  visibility: visible !important; display: flex !important; opacity: 1 !important;
  position: fixed !important; top: .85rem; left: .85rem; z-index: 999999;
}}
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapsedControl"] button {{
  display: inline-flex !important; align-items: center; gap: .5rem;
  width: auto !important; height: 2.5rem !important; padding: 0 1.05rem 0 .8rem !important;
  background: linear-gradient(180deg, #2f5b5e 0%, #204449 100%) !important;
  border: 1px solid #1b3a3e !important; border-radius: 12px !important;
  box-shadow: 0 10px 22px -12px rgba(4,20,32,.7), inset 0 1px 0 rgba(255,255,255,.18) !important;
  cursor: pointer; transition: transform .15s ease, box-shadow .15s ease;
}}
[data-testid="stExpandSidebarButton"]:hover,
[data-testid="stSidebarCollapsedControl"] button:hover {{
  transform: translateY(-1px);
  box-shadow: 0 14px 26px -12px rgba(4,20,32,.75), inset 0 1px 0 rgba(255,255,255,.22) !important;
}}
[data-testid="stExpandSidebarButton"] *,
[data-testid="stSidebarCollapsedControl"] button * {{ color: #fff !important; fill: #fff !important; }}
[data-testid="stExpandSidebarButton"]::after,
[data-testid="stSidebarCollapsedControl"] button::after {{
  content: "Open Menu"; font-size: .86rem; font-weight: 700; letter-spacing: .01em; color: #fff;
}}
/* while the sidebar is closed, keep page content clear of the floating button */
.stApp:has([data-testid="stExpandSidebarButton"]) .block-container {{ padding-top: 4.4rem; }}

/* close button inside the sidebar: a small labelled pill instead of a bare icon */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapseButton"] button {{ opacity: 1 !important; visibility: visible !important; }}
[data-testid="stSidebarCollapseButton"] button,
button[data-testid="stSidebarCollapseButton"] {{
  display: inline-flex !important; align-items: center; gap: .35rem;
  width: auto !important; height: 2rem !important; padding: 0 .7rem !important;
  background: rgba(134,185,177,.14) !important; border: 1px solid rgba(134,185,177,.32) !important;
  border-radius: 9px !important; cursor: pointer;
}}
[data-testid="stSidebarCollapseButton"] button:hover,
button[data-testid="stSidebarCollapseButton"]:hover {{ background: rgba(134,185,177,.26) !important; }}
[data-testid="stSidebarCollapseButton"] button::after,
button[data-testid="stSidebarCollapseButton"]::after {{
  content: "Hide menu"; font-size: .74rem; font-weight: 650; color: #cfe6e3;
}}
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
/* Primary actions must read as clearly clickable: solid deep brand, white text,
   a crisp inset highlight and a lift on hover. The old sage gradient was low
   contrast and looked disabled ("faded buttons"). */
.stButton > button[kind="primary"] {{
  background: linear-gradient(180deg, #2f5b5e 0%, #204449 100%);
  border: 1px solid #1b3a3e; color: #fff !important;
  box-shadow: 0 10px 22px -12px rgba(4,20,32,.7), inset 0 1px 0 rgba(255,255,255,.18);
}}
.stButton > button[kind="primary"]:hover {{
  background: linear-gradient(180deg, #35676a 0%, #24494e 100%);
  color: #fff !important; transform: translateY(-1px);
  box-shadow: 0 14px 26px -12px rgba(4,20,32,.75), inset 0 1px 0 rgba(255,255,255,.22);
}}
.stButton > button[kind="primary"]:active {{ transform: translateY(0); }}
/* Form submit buttons render as kind="primaryFormSubmit" -- a different class
   from .stButton > button, so they need their own rules. */
button[kind="primaryFormSubmit"], button[kind="secondaryFormSubmit"],
[data-testid="stBaseButton-primaryFormSubmit"], [data-testid="stBaseButton-secondaryFormSubmit"] {{
  border-radius: 10px; font-weight: 680; font-size: .9rem; letter-spacing: .01em;
  transition: transform .14s cubic-bezier(.2,.8,.2,1), box-shadow .18s ease,
              background .18s ease, border-color .18s ease;
}}
button[kind="primaryFormSubmit"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background: linear-gradient(180deg, #2f5b5e 0%, #204449 100%) !important;
  border: 1px solid #1b3a3e !important; color: #fff !important;
  min-height: 2.65rem; padding: .62rem 1.35rem !important;
  box-shadow: 0 10px 22px -12px rgba(4,20,32,.7), inset 0 1px 0 rgba(255,255,255,.18) !important;
}}
button[kind="primaryFormSubmit"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{
  background: linear-gradient(180deg, #35676a 0%, #24494e 100%) !important;
  color: #fff !important; transform: translateY(-1px);
  box-shadow: 0 14px 26px -12px rgba(4,20,32,.75), inset 0 1px 0 rgba(255,255,255,.22) !important;
}}
button[kind="primaryFormSubmit"]:active, [data-testid="stBaseButton-primaryFormSubmit"]:active {{
  transform: translateY(0);
}}
button[kind="secondaryFormSubmit"], [data-testid="stBaseButton-secondaryFormSubmit"] {{
  background: #fff !important; color: var(--sp-ink) !important;
  border: 1px solid var(--sp-line) !important; min-height: 2.65rem;
  box-shadow: 0 1px 2px rgba(4,20,32,.04);
}}
button[kind="secondaryFormSubmit"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {{
  border-color: var(--sp-brand) !important; color: var(--sp-ink) !important;
  background: #f2f8f7 !important; transform: translateY(-1px);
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

/* =========================================================== dashboard charts */
/* Hand-drawn SVG charts (components/charts.py). Motion is CSS-only and is
   disabled wholesale by the prefers-reduced-motion block at the end. */
.sp-ch-tile {{
  position: relative; height: 100%; overflow: hidden;
  background: var(--sp-surface); border: 1px solid var(--sp-line);
  border-radius: var(--sp-radius); box-shadow: var(--sp-shadow);
  padding: 1rem 1.15rem 1.05rem;
}}
.sp-ch-tile::before {{
  content: ""; position: absolute; inset: 0 auto 0 0; width: 3px;
  background: var(--sp-accent, var(--sp-brand));
}}
.sp-ch-tile-top {{ display: flex; align-items: center; justify-content: space-between; gap: .5rem; }}
.sp-ch-tile-label {{
  font-size: .68rem; font-weight: 750; letter-spacing: .09em; text-transform: uppercase;
  color: var(--sp-ink-3);
}}
.sp-ch-tile-icon {{ font-size: .95rem; line-height: 1; }}
.sp-ch-tile-value {{
  font-size: 1.85rem; font-weight: 780; color: var(--sp-ink); line-height: 1.1;
  margin-top: .3rem; letter-spacing: -.02em;
}}
.sp-ch-tile-hint {{ font-size: .76rem; color: var(--sp-ink-2); margin-top: .25rem; }}
.sp-ch-tile-track {{
  height: 5px; border-radius: 99px; background: #e3eae9; overflow: hidden; margin-top: .6rem;
}}
.sp-ch-tile-track > span {{
  display: block; height: 100%; border-radius: 99px;
  animation: sp-grow-x .9s cubic-bezier(.2,.8,.2,1) both; transform-origin: left;
}}

/* ---------- donut ---------- */
.sp-ch-donut {{ display: flex; align-items: center; gap: 1.3rem; flex-wrap: wrap; }}
.sp-ch-donut-wrap {{ position: relative; flex: none; }}
.sp-ch-center {{
  position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; text-align: center; pointer-events: none;
}}
.sp-ch-center-value {{ font-size: 1.5rem; font-weight: 800; color: var(--sp-ink); line-height: 1; }}
.sp-ch-center-value-sm {{ font-size: .92rem; }}
.sp-ch-center-label {{
  font-size: .62rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
  color: var(--sp-ink-3); margin-top: .15rem;
}}
.sp-ch-legend {{ display: flex; flex-direction: column; gap: .42rem; min-width: 0; flex: 1; }}
.sp-ch-legend-item {{ display: flex; align-items: center; gap: .5rem; font-size: .82rem; color: var(--sp-ink-2); }}
.sp-ch-dot {{ width: 9px; height: 9px; border-radius: 3px; flex: none; }}
.sp-ch-legend-label {{ flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.sp-ch-legend-value {{ color: var(--sp-ink); }}

/* ---------- arc draw-in ---------- */
.sp-arc {{ animation: sp-arc-in 1.1s cubic-bezier(.2,.8,.2,1) both; }}

/* ---------- horizontal bars ---------- */
.sp-ch-bars {{ display: flex; flex-direction: column; gap: .72rem; }}
.sp-ch-bar {{ animation: sp-rise .5s cubic-bezier(.2,.8,.2,1) both; }}
.sp-ch-bar-head {{
  display: flex; align-items: baseline; justify-content: space-between; gap: .75rem;
  font-size: .82rem; margin-bottom: .26rem;
}}
.sp-ch-bar-label {{
  color: var(--sp-ink); font-weight: 640; min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}}
.sp-ch-bar-value {{ color: var(--sp-ink-2); font-weight: 700; white-space: nowrap; font-size: .8rem; }}
.sp-ch-bar-track {{ height: 8px; border-radius: 99px; background: #e3eae9; overflow: hidden; }}
.sp-ch-bar-fill {{
  display: block; height: 100%; border-radius: 99px; min-width: 3px;
  animation: sp-grow-x .95s cubic-bezier(.2,.8,.2,1) both; transform-origin: left;
}}
.sp-ch-bar-sub {{ font-size: .74rem; color: var(--sp-ink-3); margin-top: .22rem; }}

/* ---------- readiness ring ---------- */
.sp-ch-ring {{ position: relative; }}

/* ---------- sparkline ---------- */
.sp-ch-spark {{ display: block; overflow: visible; }}

/* ---------- hero stat row (dashboard) ---------- */
.sp-dash-hero {{ position: relative; }}
.sp-dash-hero .sp-hero-stats {{
  display: flex; gap: 1.9rem; flex-wrap: wrap; margin: 1.05rem 0 0;
  position: relative; z-index: 1;
}}
.sp-dash-hero .sp-hero-stat {{ min-width: 84px; }}
.sp-dash-hero .sp-hero-stat b {{
  display: block; font-size: 1.42rem; font-weight: 780; color: #fff; line-height: 1.1;
  letter-spacing: -.02em;
}}
.sp-dash-hero .sp-hero-stat span {{
  display: block; font-size: .7rem; font-weight: 640; letter-spacing: .07em;
  text-transform: uppercase; color: #9fc4c1; margin-top: .18rem;
}}

/* ---------- pipeline rows ---------- */
.sp-pipe {{
  display: flex; align-items: center; gap: 1rem; padding: .85rem 0;
  border-bottom: 1px solid var(--sp-line-2);
}}
.sp-pipe:last-child {{ border-bottom: none; }}
.sp-pipe-body {{ flex: 1; min-width: 0; }}
.sp-pipe-title {{ font-size: .9rem; font-weight: 680; color: var(--sp-ink); margin: 0; }}
.sp-pipe-sub {{ font-size: .78rem; color: var(--sp-ink-3); margin: .12rem 0 .4rem; }}
.sp-pipe-meta {{ display: flex; flex-wrap: wrap; gap: .35rem; align-items: center; }}
.sp-pipe-side {{ display: flex; flex-direction: column; align-items: flex-end; gap: .3rem; flex: none; }}
.sp-pipe-days {{ font-size: .74rem; color: var(--sp-ink-2); white-space: nowrap; }}

/* ---------- quick actions ---------- */
/* Tiles are Streamlit buttons (key prefix dash_qa_) so they keep the websocket
   session; they are styled to look like cards. */
div[class*="st-key-dash_qa_"] button {{
  justify-content: flex-start; text-align: left; width: 100%; min-height: 3.05rem;
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: 12px;
  padding: .65rem .9rem !important; color: var(--sp-ink);
  font-size: .82rem; font-weight: 660; line-height: 1.3;
  box-shadow: 0 1px 2px rgba(4,20,32,.04);
  transition: transform .18s cubic-bezier(.2,.8,.2,1), border-color .18s ease, box-shadow .2s ease;
}}
div[class*="st-key-dash_qa_"] button:hover {{
  transform: translateY(-2px); border-color: var(--sp-sage); color: var(--sp-brand);
  box-shadow: 0 12px 24px -18px rgba(4,20,32,.6); background: #fff;
}}
div[class*="st-key-dash_qa_"] button:focus:not(:active) {{ border-color: var(--sp-brand); }}
div[class*="st-key-dash_qa_"] button p {{ font-size: .82rem; font-weight: 660; }}

/* ---------- activity feed ---------- */
.sp-feed {{ list-style: none; margin: 0; padding: 0; position: relative; }}
.sp-feed li {{ position: relative; padding: 0 0 .8rem 1.35rem; margin: 0 0 .1rem; }}
.sp-feed li::before {{
  content: ""; position: absolute; left: 3px; top: .42rem; width: 8px; height: 8px;
  border-radius: 50%; background: var(--sp-sage); box-shadow: 0 0 0 3px var(--sp-brand-soft);
}}
.sp-feed li::after {{
  content: ""; position: absolute; left: 6.5px; top: 1.1rem; bottom: 0; width: 1px;
  background: var(--sp-line);
}}
.sp-feed li:last-child::after {{ display: none; }}
.sp-feed .sp-feed-title {{ font-size: .84rem; font-weight: 640; color: var(--sp-ink); }}
.sp-feed .sp-feed-meta {{ font-size: .74rem; color: var(--sp-ink-3); margin-top: .1rem; }}

@keyframes sp-grow-x {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
@keyframes sp-rise {{ from {{ opacity: 0; transform: translateY(7px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes sp-arc-in {{ from {{ opacity: .25; }} to {{ opacity: 1; }} }}

@media (prefers-reduced-motion: reduce) {{
  .sp-ch-tile-track > span, .sp-ch-bar, .sp-ch-bar-fill, .sp-arc {{ animation: none !important; }}
}}
@media (max-width: 1100px) {{
  .sp-qa {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

/* =========================================================== profile page */
/* Step pills (sp_step_*), in-form headers, read-back rows and inline alerts. */
[class*="st-key-sp_step_"] button {{
  width: 100%; justify-content: flex-start; text-align: left; gap: .45rem;
  min-height: 2.55rem; padding: .5rem .8rem !important;
  font-size: .8rem !important; font-weight: 660; line-height: 1.2;
  background: #fff; border: 1px solid var(--sp-line) !important; color: var(--sp-ink-2);
  border-radius: 11px !important; box-shadow: none !important;
  transition: border-color .16s ease, color .16s ease, background .16s ease, transform .16s ease;
}}
[class*="st-key-sp_step_"] button:hover {{
  border-color: var(--sp-sage) !important; color: var(--sp-ink) !important;
  background: #f7fbfa !important; transform: translateY(-1px);
}}
[class*="st-key-sp_step_"] button p {{ font-size: .8rem !important; font-weight: 660; }}
[class*="st-key-sp_step_"] button[kind="primary"],
[class*="st-key-sp_step_"] button[kind="primaryFormSubmit"] {{
  background: linear-gradient(180deg, #2f5b5e 0%, #204449 100%) !important;
  border-color: #1b3a3e !important; color: #fff !important;
  box-shadow: 0 10px 20px -14px rgba(4,20,32,.8) !important;
}}
[class*="st-key-sp_step_"] button[kind="primary"]:hover,
[class*="st-key-sp_step_"] button[kind="primaryFormSubmit"]:hover {{
  color: #fff !important; background: linear-gradient(180deg, #35676a 0%, #24494e 100%) !important;
}}

.sp-stepbar-foot {{
  display: flex; flex-wrap: wrap; gap: .4rem; align-items: center;
  margin: .75rem 0 1.15rem;
}}
.sp-step-chip {{
  display: inline-flex; align-items: center; gap: .3rem;
  font-size: .72rem; font-weight: 680; letter-spacing: .02em;
  padding: .22rem .6rem; border-radius: 99px;
  background: var(--sp-brand-soft); color: var(--sp-brand);
  border: 1px solid #d3e2e0;
}}
.sp-step-chip.on {{ background: var(--sp-ink-teal); color: #dff0ee; border-color: #0b3a42; }}
.sp-step-chip.done {{ background: var(--sp-green-soft); color: var(--sp-green); border-color: #bfe0d2; }}
.sp-step-chip .star, .sp-form-title .star {{ color: var(--sp-amber); }}

/* in-form header */
.sp-form-head {{ margin: 0 0 1.05rem; padding: 0 0 .85rem; border-bottom: 1px solid var(--sp-line-2); }}
.sp-form-title {{
  font-size: 1.06rem; font-weight: 740; color: var(--sp-ink); letter-spacing: -.005em;
  display: block;
}}
.sp-form-sub {{ font-size: .82rem; color: var(--sp-ink-2); margin: .35rem 0 0; line-height: 1.55; max-width: 68ch; }}

/* completion stat with the ring beside the number */
.sp-stat-ring .sp-ring-row {{ display: flex; align-items: center; gap: .85rem; margin-top: .3rem; }}
.sp-stat-ring .sp-stat-value {{ font-size: 1.6rem; }}
.sp-stat-ring .sp-stat-hint {{ margin-top: .12rem; }}

/* inline alert strip under the summary */
.sp-alert {{
  background: var(--sp-surface); border: 1px solid var(--sp-line);
  border-left: 3px solid var(--sp-sage); border-radius: 10px;
  padding: .62rem .9rem; font-size: .83rem; color: var(--sp-ink-2); margin-top: .5rem;
}}
.sp-alert.amber {{ border-left-color: var(--sp-amber); background: #fdfaf3; }}
.sp-alert b {{ color: var(--sp-ink); }}

/* read-back rows */
.sp-recap-row {{
  display: flex; align-items: baseline; justify-content: space-between; gap: 1rem;
  padding: .42rem 0; border-bottom: 1px solid var(--sp-line-2); font-size: .83rem;
}}
.sp-recap-row:last-child {{ border-bottom: none; }}
.sp-recap-row > span {{ color: var(--sp-ink-3); }}
.sp-recap-row b {{ color: var(--sp-ink); font-weight: 660; text-align: right; }}

/* forms on this page: a little more air, labels clearly above the field */
[data-testid="stForm"] {{ padding: 1.3rem 1.35rem 1.15rem; }}
[data-testid="stForm"] label p {{ font-size: .82rem !important; font-weight: 650; color: var(--sp-ink-2); }}
[data-testid="stForm"] [data-testid="stWidgetLabel"] {{ margin-bottom: .18rem; }}
[data-testid="stForm"] .stTextInput, [data-testid="stForm"] .stNumberInput,
[data-testid="stForm"] .stSelectbox, [data-testid="stForm"] .stMultiSelect,
[data-testid="stForm"] .stTextArea {{ margin-bottom: .15rem; }}
/* the two submit buttons sit side by side (each in its own st.column) */
[data-testid="stForm"] [data-testid="stFormSubmitButton"] button {{ width: 100%; }}
[data-testid="stForm"] [data-testid="stFormSubmitButton"] {{ margin-top: .35rem; }}

/* the multiselect tags follow the brand, not the framework default */
[data-testid="stMultiSelect"] span[data-tag] {{
  background: var(--sp-brand) !important; color: #fff !important;
  border-radius: 7px !important; font-size: .78rem !important; font-weight: 640;
}}
[data-testid="stMultiSelect"] span[data-tag] button {{ color: #fff !important; opacity: .85; }}
[data-testid="stMultiSelect"] span[data-tag] button:hover {{ opacity: 1; }}

/* a light rise on card entry — one element, one pass */
[data-testid="stForm"] {{ animation: sp-form-in .34s cubic-bezier(.2,.8,.2,1) both; }}
@keyframes sp-form-in {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{
  [data-testid="stForm"] {{ animation: none !important; }}
}}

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