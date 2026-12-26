"""Public first-page stylesheet for StudyPath.

Kept in its own module so the landing page can be restyled without touching the
signed-in application's theme. Every selector is scoped under `.st-key-lp` /
`.st-key-lp_auth` (the `st.container(key=...)` wrappers used by
`render_landing()`), so nothing here can bleed into the workspace pages.

Design rules for this page:
  * only the five swatch colours (plus derived tints) are used
  * one spacing variable drives the vertical rhythm
  * the page runs full-bleed; nothing floats in a narrow column
  * motion is opt-out via `prefers-reduced-motion`
"""
from __future__ import annotations

LANDING_CSS = """
<style>
/* =========================================================== tokens */
.st-key-lp {
  --lp-ink: #041420;
  --lp-ink-2: #042631;
  --lp-slate: #4b7273;
  --lp-sage: #86b9b1;
  --lp-pale: #cfd6d6;

  --lp-bg: #eef2f1;
  --lp-card: #ffffff;
  --lp-line: #dbe3e1;
  --lp-line-soft: #e9efee;
  --lp-muted: #6f8a88;
  --lp-text: #40595c;

  --lp-r-card: 16px;
  --lp-r-panel: 22px;
  --lp-r-chip: 999px;

  --lp-pad-x: clamp(22px, 5vw, 76px);
  --lp-rhythm: clamp(2.8rem, 5.4vw, 4.2rem);
  --lp-shadow-1: 0 1px 2px rgba(4, 20, 32, .05), 0 12px 28px -18px rgba(4, 20, 32, .32);
  --lp-shadow-2: 0 2px 4px rgba(4, 20, 32, .06), 0 26px 50px -30px rgba(4, 20, 32, .5);
  --lp-ease: cubic-bezier(.2, .8, .2, 1);

  background: var(--lp-bg);
}

/* =========================================================== page chrome */
/* Full-bleed landing.
   1) Zero the padding / max-width of EVERY Streamlit wrapper above the page.
      Streamlit renames these between versions (block-container,
      stMainBlockContainer, stAppViewBlockContainer, stMain, stAppViewContainer),
      so all of them are listed. (The old `.st-key-lp .block-container` selector
      never matched: block-container is an ANCESTOR of .st-key-lp, not a child.)
   2) Force the landing root itself to 100% width with no margin. */
.stApp.stApp:has(.st-key-lp) [data-testid="stMain"],
.stApp.stApp:has(.st-key-lp) [data-testid="stMainBlockContainer"],
.stApp.stApp:has(.st-key-lp) [data-testid="stAppViewBlockContainer"],
.stApp.stApp:has(.st-key-lp) .block-container {
  max-width: 100% !important;
  width: 100% !important;
  padding-left: 0 !important;
  padding-right: 0 !important;
  padding-top: 0 !important;
  padding-bottom: 0 !important;
  margin-left: 0 !important;
  margin-right: 0 !important;
}
.stApp.stApp:has(.st-key-lp) [data-testid="stMain"] { overflow-x: clip; }
.stApp:has(.st-key-lp) [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] > .st-key-lp),
.stApp:has(.st-key-lp) [data-testid="stVerticalBlock"]:has(> .st-key-lp) { gap: 0 !important; }
.st-key-lp { box-sizing: border-box; width: 100% !important; max-width: 100% !important; margin: 0 !important; }
/* Hide the app chrome only while the landing container is on screen. `:has()`
   keeps this rule local to the public page; the signed-in sidebar is not a
   descendant of .st-key-lp and is therefore untouched. */
.stApp:has(.st-key-lp) [data-testid="stSidebar"],
.stApp:has(.st-key-lp) [data-testid="stSidebarCollapsedControl"],
.stApp:has(.st-key-lp) [data-testid="stExpandSidebarButton"],
.stApp:has(.st-key-lp) [data-testid="stSidebarNavCollapseIcon"] { display: none !important; }
/* Streamlit's own fixed top bar sits above our sticky header and swallows the
   clicks on its buttons -- collapse it while the landing container exists. */
.stApp:has(.st-key-lp) [data-testid="stHeader"] {
  height: 0 !important; min-height: 0 !important; pointer-events: none !important;
  background: transparent !important;
}
.stApp:has(.st-key-lp) [data-testid="stToolbar"],
.stApp:has(.st-key-lp) [data-testid="stDecoration"],
.stApp:has(.st-key-lp) [data-testid="stAppDeployButton"],
.stApp:has(.st-key-lp) .stAppDeployButton { display: none !important; }

.st-key-lp > div > [data-testid="stVerticalBlock"] { gap: 0 !important; }
/* The two injected <style> blocks are zero-height elements, but Streamlit still
   charges them its 16px container gap -- which shows up as a dead band above
   the header. Take style-only containers out of the layout entirely. */
.stApp:has(.st-key-lp) .stElementContainer:has(> .stMarkdown > div > style) { display: none !important; }
.stApp:has(.st-key-lp) .stElementContainer:has(style) { display: none !important; }
.st-key-lp [data-testid="stVerticalBlock"] { scroll-margin-top: 88px; }
.st-key-lp .stElementContainer { margin: 0 !important; }
#sp-signin { scroll-margin-top: 88px; }

/* =========================================================== header */
.st-key-lp .sp-head {
  position: sticky; top: 0; z-index: 50;
  display: flex; align-items: center; justify-content: space-between; gap: 1.4rem;
  min-height: 70px; padding: 0 var(--lp-pad-x);
  background: rgba(238, 242, 241, .84);
  -webkit-backdrop-filter: blur(16px) saturate(1.4);
  backdrop-filter: blur(16px) saturate(1.4);
  border-bottom: 1px solid var(--lp-line);
}
.st-key-lp .sp-head::after {
  content: ""; position: absolute; inset: auto 0 -1px 0; height: 1px; pointer-events: none;
  background: linear-gradient(90deg, transparent, var(--lp-sage), transparent);
  opacity: .55;
}
.st-key-lp .sp-logo {
  display: inline-flex; align-items: center; gap: .6rem; text-decoration: none !important;
  font-size: 1.16rem; font-weight: 780; letter-spacing: -.025em; color: var(--lp-ink) !important;
}
.st-key-lp .sp-logo .glyph {
  width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center;
  background: linear-gradient(140deg, var(--lp-sage), var(--lp-slate));
  color: var(--lp-ink); font-size: .82rem; font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, .5), 0 12px 24px -14px rgba(4, 20, 32, .8);
  transition: transform .4s var(--lp-ease);
}
.st-key-lp .sp-logo:hover .glyph { transform: rotate(-10deg) scale(1.07); }

.st-key-lp .sp-navlinks { display: flex; align-items: center; gap: .15rem; }
.st-key-lp .sp-navlinks a {
  position: relative; text-decoration: none !important; color: var(--lp-muted) !important;
  font-size: .86rem; font-weight: 620; padding: .5rem .8rem; border-radius: 9px;
  transition: color .18s ease, background .18s ease;
}
.st-key-lp .sp-navlinks a::after {
  content: ""; position: absolute; left: .8rem; right: .8rem; bottom: .28rem; height: 2px;
  border-radius: 2px; background: var(--lp-slate);
  transform: scaleX(0); transform-origin: left; transition: transform .28s var(--lp-ease);
}
.st-key-lp .sp-navlinks a:hover { color: var(--lp-ink) !important; background: rgba(75, 114, 115, .08); }
.st-key-lp .sp-navlinks a:hover::after { transform: scaleX(1); }

.st-key-lp .sp-actions { display: flex; align-items: center; gap: .5rem; }
.st-key-lp .sp-actions a {
  text-decoration: none !important; font-size: .85rem; font-weight: 700; white-space: nowrap;
  padding: .58rem 1.1rem; border-radius: 11px;
  transition: transform .2s var(--lp-ease), box-shadow .26s ease, background .2s ease, border-color .2s ease;
}
.st-key-lp .sp-actions a.quiet {
  color: var(--lp-ink-2) !important; border: 1px solid var(--lp-line); background: transparent;
}
.st-key-lp .sp-actions a.quiet:hover { border-color: var(--lp-sage); background: #e6efee; }
.st-key-lp .sp-actions a.loud {
  color: #fff !important; background: linear-gradient(135deg, var(--lp-slate), #6a9793);
  box-shadow: 0 16px 28px -16px rgba(4, 20, 32, .85), inset 0 1px 0 rgba(255, 255, 255, .26);
}
.st-key-lp .sp-actions a.loud:hover { transform: translateY(-2px); box-shadow: 0 22px 34px -16px rgba(4, 20, 32, .95); }

/* =========================================================== hero */
.st-key-lp .sp-lp-hero {
  position: relative; overflow: hidden; isolation: isolate;
  padding: clamp(2.4rem, 5vw, 4.2rem) var(--lp-pad-x) clamp(2.4rem, 5vw, 3.8rem);
  display: grid; grid-template-columns: 1.02fr .98fr; gap: clamp(2rem, 4vw, 3.4rem);
  align-items: center; color: #fff;
  background:
    radial-gradient(90% 120% at 92% 6%, rgba(134, 185, 177, .32), transparent 56%),
    radial-gradient(80% 100% at 0% 100%, rgba(75, 114, 115, .5), transparent 62%),
    linear-gradient(135deg, var(--lp-ink) 0%, var(--lp-ink-2) 52%, #11505a 100%);
  border-bottom: 1px solid rgba(134, 185, 177, .18);
}
.st-key-lp .sp-lp-hero::before {
  content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none;
  background-image: radial-gradient(rgba(134, 185, 177, .16) 1px, transparent 1px);
  background-size: 22px 22px;
  -webkit-mask-image: radial-gradient(120% 100% at 15% 0%, #000 0%, transparent 62%);
  mask-image: radial-gradient(120% 100% at 15% 0%, #000 0%, transparent 62%);
}
.st-key-lp .sp-lp-hero::after {
  content: ""; position: absolute; z-index: -1; right: -140px; top: -180px;
  width: 460px; height: 460px; border-radius: 50%; pointer-events: none;
  background: radial-gradient(circle, rgba(134, 185, 177, .38), transparent 68%);
  animation: lp-drift 17s ease-in-out infinite;
}
.st-key-lp .sp-lp-eyebrow {
  display: inline-flex; align-items: center; gap: .5rem;
  font-size: .67rem; font-weight: 780; letter-spacing: .17em; text-transform: uppercase;
  color: var(--lp-sage); margin: 0 0 1rem;
}
.st-key-lp .sp-lp-eyebrow::before {
  content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--lp-sage);
  animation: lp-ping 2.6s ease-out infinite;
}
.st-key-lp .sp-lp-hero h1 {
  margin: 0 0 1rem; color: #fff; font-weight: 800; letter-spacing: -.035em;
  font-size: clamp(2.1rem, 3.7vw, 3.05rem); line-height: 1.05; text-wrap: balance;
  animation: lp-rise .7s var(--lp-ease) both;
}
.st-key-lp .sp-lp-hero h1 em {
  font-style: normal;
  background: linear-gradient(100deg, var(--lp-sage), #dff5f1 52%, var(--lp-sage));
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.st-key-lp .sp-lp-hero p.lede {
  margin: 0 0 1.6rem; max-width: 47ch; color: #b9d3d0; font-size: 1rem; line-height: 1.72;
}
.st-key-lp .sp-lp-hero .cta { display: flex; flex-wrap: wrap; gap: .6rem; }
.st-key-lp .sp-lp-hero .cta a {
  display: inline-flex; align-items: center; gap: .45rem; text-decoration: none !important;
  font-size: .88rem; font-weight: 760; padding: .84rem 1.35rem; border-radius: 12px;
  transition: transform .22s var(--lp-ease), box-shadow .26s ease, background .2s ease;
}
.st-key-lp .sp-lp-hero .cta a.go {
  color: var(--lp-ink) !important; background: linear-gradient(135deg, var(--lp-sage), var(--lp-slate));
  box-shadow: 0 20px 34px -18px rgba(134, 185, 177, .9), inset 0 1px 0 rgba(255, 255, 255, .5);
}
.st-key-lp .sp-lp-hero .cta a.go:hover { transform: translateY(-3px); box-shadow: 0 26px 40px -18px rgba(134, 185, 177, 1); }
.st-key-lp .sp-lp-hero .cta a.see {
  color: #dbeeec !important; border: 1px solid rgba(134, 185, 177, .42); background: rgba(255, 255, 255, .04);
}
.st-key-lp .sp-lp-hero .cta a.see:hover { background: rgba(134, 185, 177, .16); border-color: rgba(134, 185, 177, .7); }
.st-key-lp .sp-lp-hero .sp-assure { display: flex; flex-wrap: wrap; gap: .45rem; margin: 1.4rem 0 0; }
.st-key-lp .sp-lp-hero .sp-assure span {
  display: inline-flex; align-items: center; gap: .38rem; font-size: .75rem; color: #cfe6e3;
  background: rgba(134, 185, 177, .12); border: 1px solid rgba(134, 185, 177, .26);
  border-radius: var(--lp-r-chip); padding: .34rem .78rem;
}

/* ---------- hero illustration (real file, base64-inlined by Python) */
.st-key-lp .sp-lp-hero .art {
  position: relative; border-radius: 20px; overflow: hidden;
  border: 1px solid rgba(134, 185, 177, .3);
  box-shadow: 0 34px 66px -38px rgba(2, 12, 18, .95), inset 0 1px 0 rgba(255, 255, 255, .14);
  animation: lp-rise .85s .1s var(--lp-ease) both;
  transform: rotate(.6deg);
  transition: transform .5s var(--lp-ease);
}
.st-key-lp .sp-lp-hero .art:hover { transform: rotate(0deg) translateY(-4px); }
.st-key-lp .sp-lp-hero .art img { display: block; width: 100%; height: auto; }
.st-key-lp .sp-lp-hero .art::after {
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(180deg, transparent 55%, rgba(4, 20, 32, .34) 100%);
}
.st-key-lp .sp-lp-hero .art .tag {
  position: absolute; z-index: 1; left: 1rem; bottom: 1rem;
  display: inline-flex; align-items: center; gap: .5rem;
  font-size: .74rem; font-weight: 660; color: #e6f4f2;
  background: rgba(4, 20, 32, .62); border: 1px solid rgba(134, 185, 177, .34);
  border-radius: var(--lp-r-chip); padding: .36rem .8rem;
  -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px);
}
.st-key-lp .sp-lp-hero .art .tag b { color: var(--lp-sage); font-weight: 760; }

/* =========================================================== sections */
.st-key-lp .sp-sec { padding: var(--lp-rhythm) var(--lp-pad-x) 0; }
.st-key-lp .sp-kicker {
  display: inline-flex; align-items: center; gap: .55rem; margin: 0 0 .75rem;
  font-size: .66rem; font-weight: 780; letter-spacing: .17em; text-transform: uppercase;
  color: var(--lp-slate);
}
.st-key-lp .sp-kicker::before { content: ""; width: 22px; height: 1px; background: var(--lp-sage); }
.st-key-lp .sp-title {
  margin: 0 0 .75rem; max-width: 32ch; color: var(--lp-ink); text-wrap: balance;
  font-size: clamp(1.6rem, 2.6vw, 2.1rem); font-weight: 790; letter-spacing: -.028em; line-height: 1.12;
}
.st-key-lp .sp-lede { margin: 0; max-width: 60ch; color: var(--lp-text); font-size: .96rem; line-height: 1.72; }

/* ---------- main features: image cards ------------------------------- */
.st-key-lp .sp-feats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1.15rem; margin-top: 2.1rem; }
.st-key-lp .sp-feat {
  position: relative; overflow: hidden; background: var(--lp-card);
  border: 1px solid var(--lp-line); border-radius: var(--lp-r-card);
  box-shadow: var(--lp-shadow-1);
  transition: transform .32s var(--lp-ease), box-shadow .34s ease, border-color .3s ease;
}
.st-key-lp .sp-feat:hover { transform: translateY(-6px); box-shadow: var(--lp-shadow-2); border-color: var(--lp-sage); }
.st-key-lp .sp-feat .pic {
  position: relative; margin: 0; aspect-ratio: 16 / 10; overflow: hidden;
  background: #e8eeed; border-bottom: 1px solid var(--lp-line-soft);
}
.st-key-lp .sp-feat .pic img {
  width: 100%; height: 100%; object-fit: cover; display: block;
  transition: transform .6s var(--lp-ease);
}
.st-key-lp .sp-feat:hover .pic img { transform: scale(1.06); }
.st-key-lp .sp-feat .pic::after {
  content: ""; position: absolute; inset: 0;
  background: linear-gradient(180deg, rgba(4, 20, 32, 0) 58%, rgba(4, 20, 32, .16) 100%);
}
.st-key-lp .sp-feat .body { padding: 1.15rem 1.25rem 1.35rem; }
.st-key-lp .sp-feat .idx {
  display: inline-grid; place-items: center; width: 26px; height: 26px; margin-bottom: .7rem;
  border-radius: 8px; font-size: .72rem; font-weight: 800;
  color: var(--lp-slate); background: #eaf3f1; border: 1px solid #d6e6e3;
  transition: background .3s ease, color .3s ease;
}
.st-key-lp .sp-feat:hover .idx { background: linear-gradient(140deg, var(--lp-sage), var(--lp-slate)); color: var(--lp-ink); }
.st-key-lp .sp-feat h3 { margin: 0 0 .42rem; font-size: .98rem; font-weight: 740; letter-spacing: -.012em; color: var(--lp-ink); }
.st-key-lp .sp-feat p { margin: 0; font-size: .84rem; line-height: 1.62; color: var(--lp-text); }

/* ---------- how it works: 4 steps on a filling rail ------------------- */
.st-key-lp .sp-flow {
  position: relative; display: grid; grid-template-columns: repeat(4, 1fr);
  gap: 1.15rem; margin-top: 2.2rem;
}
.st-key-lp .sp-flow::before,
.st-key-lp .sp-flow::after {
  content: ""; position: absolute; left: 12.5%; right: 12.5%; top: 27px; height: 2px; border-radius: 2px;
}
.st-key-lp .sp-flow::before { background: var(--lp-line); }
.st-key-lp .sp-flow::after {
  background: linear-gradient(90deg, var(--lp-sage), var(--lp-slate));
  transform: scaleX(0); transform-origin: left;
  animation: lp-rail 1.5s .35s var(--lp-ease) forwards;
}
.st-key-lp .sp-flow .item {
  position: relative; z-index: 1; padding-top: 0;
  display: flex; flex-direction: column;
  animation: lp-rise .7s var(--lp-ease) both;
}
.st-key-lp .sp-flow .item:nth-child(2) { animation-delay: .1s; }
.st-key-lp .sp-flow .item:nth-child(3) { animation-delay: .2s; }
.st-key-lp .sp-flow .item:nth-child(4) { animation-delay: .3s; }
.st-key-lp .sp-flow .pin {
  width: 54px; height: 54px; border-radius: 50%; display: grid; place-items: center;
  margin: 0 auto 1rem; font-size: .95rem; font-weight: 800; color: var(--lp-slate);
  background: var(--lp-card); border: 1px solid var(--lp-line);
  box-shadow: 0 10px 22px -16px rgba(4, 20, 32, .6);
  transition: background .32s ease, color .32s ease, transform .32s var(--lp-ease), border-color .3s ease;
}
.st-key-lp .sp-flow .item:hover .pin {
  background: linear-gradient(140deg, var(--lp-sage), var(--lp-slate));
  color: var(--lp-ink); border-color: transparent; transform: scale(1.07);
}
.st-key-lp .sp-flow .card {
  flex: 1;
  background: var(--lp-card); border: 1px solid var(--lp-line);
  border-radius: var(--lp-r-card); padding: 1.1rem 1.2rem 1.25rem; text-align: center;
  box-shadow: var(--lp-shadow-1);
  transition: transform .3s var(--lp-ease), box-shadow .32s ease, border-color .3s ease;
}
.st-key-lp .sp-flow .item:hover .card { transform: translateY(-5px); box-shadow: var(--lp-shadow-2); border-color: var(--lp-sage); }
.st-key-lp .sp-flow h3 { margin: 0 0 .4rem; font-size: .95rem; font-weight: 740; letter-spacing: -.012em; color: var(--lp-ink); }
.st-key-lp .sp-flow p { margin: 0; font-size: .82rem; line-height: 1.6; color: var(--lp-text); }

/* =========================================================== sign in */
.st-key-lp_auth {
  /* Streamlit gives blocks width:100%; margin would then push the panel past
     the right edge, so let it size to the space it is actually given. */
  width: auto !important; max-width: none !important;
  margin: var(--lp-rhythm) var(--lp-pad-x) 0;
  padding: clamp(1.6rem, 3vw, 2.4rem) clamp(1.4rem, 3vw, 2.4rem) 1.3rem;
  background: var(--lp-card); border: 1px solid var(--lp-line); border-radius: var(--lp-r-panel);
  box-shadow: var(--lp-shadow-2);
}
.st-key-lp_auth .intro { position: sticky; top: 96px; }
.st-key-lp_auth .title {
  margin: 0 0 .6rem; font-size: clamp(1.4rem, 2.2vw, 1.62rem); font-weight: 790;
  letter-spacing: -.026em; color: var(--lp-ink);
}
.st-key-lp_auth .lede { margin: 0 0 1.25rem; max-width: 40ch; font-size: .9rem; line-height: 1.68; color: var(--lp-text); }
.st-key-lp_auth .demo {
  display: flex; flex-direction: column; gap: .25rem;
  background: #edf5f4; border: 1px dashed var(--lp-sage); border-radius: 12px;
  padding: .85rem 1rem; font-size: .8rem; line-height: 1.55; color: #35565a;
}
.st-key-lp_auth .demo b { color: var(--lp-slate); font-weight: 760; }
.st-key-lp_auth .demo code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: .78rem; background: #fff; border: 1px solid var(--lp-line);
  border-radius: 6px; padding: .12rem .4rem; color: var(--lp-ink-2);
}
/* form controls inside the landing panel: keep every accent on-theme */
.st-key-lp_auth [data-testid="stForm"] {
  background: #fbfdfd; border: 1px solid var(--lp-line); border-radius: 16px; padding: 1.15rem;
}
.st-key-lp_auth button[kind="primaryFormSubmit"],
.st-key-lp_auth button[kind="primary"] {
  background: linear-gradient(135deg, var(--lp-slate), #6a9793) !important;
  color: #fff !important; border: none !important;
  box-shadow: 0 16px 28px -16px rgba(4, 20, 32, .8), inset 0 1px 0 rgba(255, 255, 255, .24) !important;
}
.st-key-lp_auth button[kind="primaryFormSubmit"]:hover,
.st-key-lp_auth button[kind="primary"]:hover { transform: translateY(-1px); }
.st-key-lp_auth [data-baseweb="tab-highlight"] { background: var(--lp-slate) !important; }
.st-key-lp_auth [aria-selected="true"] { color: var(--lp-slate) !important; }

/* =========================================================== closing cta */
.st-key-lp .sp-outro {
  position: relative; overflow: hidden;
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;
  gap: 1.6rem; margin: var(--lp-rhythm) var(--lp-pad-x) 0;
  padding: clamp(1.9rem, 4vw, 2.6rem) clamp(1.6rem, 4vw, 2.6rem);
  border-radius: var(--lp-r-panel); color: #fff;
  background:
    radial-gradient(110% 120% at 90% 0%, rgba(134, 185, 177, .34), transparent 58%),
    linear-gradient(135deg, var(--lp-ink) 0%, var(--lp-ink-2) 58%, #12525c 100%);
  box-shadow: 0 34px 64px -40px rgba(4, 20, 32, .9);
}
.st-key-lp .sp-outro h2 { margin: 0 0 .5rem; font-size: clamp(1.35rem, 2.2vw, 1.62rem); font-weight: 790; letter-spacing: -.024em; }
.st-key-lp .sp-outro p { margin: 0; max-width: 52ch; font-size: .88rem; line-height: 1.62; color: #b9d3d0; }
.st-key-lp .sp-outro a {
  display: inline-flex; align-items: center; gap: .45rem; text-decoration: none !important;
  background: linear-gradient(135deg, var(--lp-sage), #a8d2cc); color: var(--lp-ink) !important;
  font-size: .88rem; font-weight: 780; padding: .84rem 1.35rem; border-radius: 12px; white-space: nowrap;
  box-shadow: 0 18px 30px -18px rgba(134, 185, 177, .95), inset 0 1px 0 rgba(255, 255, 255, .45);
  transition: transform .2s var(--lp-ease), box-shadow .26s ease;
}
.st-key-lp .sp-outro a:hover { transform: translateY(-3px); box-shadow: 0 24px 36px -18px rgba(134, 185, 177, 1); }

/* =========================================================== footer */
.st-key-lp .sp-foot {
  margin-top: var(--lp-rhythm); border-top: 1px solid var(--lp-line);
  padding: 2.2rem var(--lp-pad-x) 0;
  display: grid; grid-template-columns: 1.5fr 1fr 1fr; gap: 2rem;
}
.st-key-lp .sp-foot .brand {
  display: flex; align-items: center; gap: .5rem; margin-bottom: .55rem;
  font-size: 1.02rem; font-weight: 780; letter-spacing: -.02em; color: var(--lp-ink);
}
.st-key-lp .sp-foot .brand em { font-style: normal; color: var(--lp-slate); }
.st-key-lp .sp-foot p { margin: 0; max-width: 32ch; font-size: .78rem; line-height: 1.68; color: var(--lp-muted); }
.st-key-lp .sp-foot .cap {
  font-size: .62rem; font-weight: 780; letter-spacing: .15em; text-transform: uppercase;
  color: var(--lp-muted); margin-bottom: .8rem;
}
.st-key-lp .sp-foot ul { list-style: none !important; margin: 0 !important; padding: 0 !important; }
.st-key-lp .sp-foot li { margin: 0 0 .5rem; padding: 0 !important; }
.st-key-lp .sp-foot li a {
  text-decoration: none !important; font-size: .8rem; color: var(--lp-text) !important;
  transition: color .16s ease, padding-left .22s var(--lp-ease);
}
.st-key-lp .sp-foot li a:hover { color: var(--lp-slate) !important; padding-left: .24rem; }
.st-key-lp .sp-bottom {
  margin-top: 2rem; border-top: 1px solid var(--lp-line);
  padding: 1.05rem var(--lp-pad-x) 1.6rem;
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: .8rem;
  font-size: .72rem; color: var(--lp-muted);
}

/* =========================================================== motion */
@keyframes lp-rise {
  from { opacity: 0; transform: translateY(16px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes lp-drift {
  0%, 100% { transform: translate3d(0, 0, 0) scale(1); }
  50%      { transform: translate3d(-16px, 20px, 0) scale(1.07); }
}
@keyframes lp-ping {
  0%   { box-shadow: 0 0 0 0 rgba(134, 185, 177, .75); }
  70%  { box-shadow: 0 0 0 9px rgba(134, 185, 177, 0); }
  100% { box-shadow: 0 0 0 0 rgba(134, 185, 177, 0); }
}
@keyframes lp-rail {
  to { transform: scaleX(1); }
}

@media (prefers-reduced-motion: reduce) {
  .st-key-lp *, .st-key-lp *::before, .st-key-lp *::after,
  .st-key-lp_auth *, .st-key-lp_auth *::before {
    animation: none !important; transition: none !important;
  }
  .st-key-lp .sp-flow::after { transform: scaleX(1); }
}

/* =========================================================== responsive */
@media (max-width: 1080px) {
  .st-key-lp .sp-lp-hero { grid-template-columns: 1fr; }
  .st-key-lp .sp-lp-hero .art { max-width: 620px; }
  .st-key-lp .sp-feats { grid-template-columns: repeat(2, 1fr); }
  .st-key-lp .sp-flow { grid-template-columns: repeat(2, 1fr); row-gap: 1.6rem; }
  .st-key-lp .sp-flow::before, .st-key-lp .sp-flow::after { display: none; }
}
@media (max-width: 780px) {
  .st-key-lp .sp-navlinks { display: none; }
  .st-key-lp .sp-feats { grid-template-columns: 1fr; }
  .st-key-lp .sp-foot { grid-template-columns: 1fr 1fr; }
  .st-key-lp_auth .intro { position: static; }
}
</style>
"""