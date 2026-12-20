"""Public first-page stylesheet for StudyPath.

Kept in its own module so the landing page can be redesigned without touching
the signed-in application's theme. Everything here is scoped under
`.st-key-lp` / `.st-key-lp_auth` (the `st.container(key=...)` wrappers used by
`render_landing()`), so it can never bleed into the workspace pages.

Design rules for this page:
  * only the five swatch colours (plus derived tints) are used
  * every gap comes from one rhythm variable -- no ad-hoc magic pixels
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

  --lp-r-card: 16px;
  --lp-r-panel: 24px;
  --lp-r-chip: 999px;

  --lp-pad-x: clamp(20px, 4.4vw, 44px);
  --lp-rhythm: clamp(2.9rem, 5.6vw, 4.4rem);
  --lp-shadow-1: 0 1px 2px rgba(4, 20, 32, .05), 0 12px 28px -18px rgba(4, 20, 32, .32);
  --lp-shadow-2: 0 2px 4px rgba(4, 20, 32, .06), 0 26px 50px -30px rgba(4, 20, 32, .5);
  --lp-ease: cubic-bezier(.2, .8, .2, 1);

  background: var(--lp-bg);
}

/* =========================================================== page chrome */
.st-key-lp .block-container,
.block-container:has(.st-key-lp) {
  max-width: 1180px !important;
  padding-top: 0 !important;
  padding-bottom: 0 !important;
}
/* Hide the app chrome only while the landing container is on screen. `:has()`
   keeps this rule local to the public page so the signed-in sidebar — which is
   NOT a descendant of .st-key-lp — is untouched. */
.stApp:has(.st-key-lp) [data-testid="stSidebar"],
.stApp:has(.st-key-lp) [data-testid="stSidebarCollapsedControl"],
.stApp:has(.st-key-lp) [data-testid="stSidebarNavCollapseIcon"] { display: none !important; }
/* Streamlit's own fixed top bar sits above our sticky header and swallows the
   clicks on its buttons -- collapse it while the landing container exists. */
.stApp:has(.st-key-lp) [data-testid="stHeader"] {
  height: 0 !important; min-height: 0 !important; pointer-events: none !important;
  background: transparent !important;
}

.st-key-lp > div > [data-testid="stVerticalBlock"] { gap: 0 !important; }
/* The two injected <style> blocks are zero-height elements, but Streamlit still
   charges them its 16px container gap -- which showed up as a dead band above
   the header. Take style-only containers out of the layout entirely. */
.stApp:has(.st-key-lp) .stElementContainer:has(> .stMarkdown > div > style) { display: none !important; }
.stApp:has(.st-key-lp) .stElementContainer:has(style) { display: none !important; }
/* Streamlit stamps an id on every block; we only need our own anchors */
.st-key-lp [data-testid="stVerticalBlock"] { scroll-margin-top: 92px; }
.st-key-lp .stElementContainer { margin: 0 !important; }
#sp-signin { scroll-margin-top: 92px; }

/* =========================================================== header */
.st-key-lp .sp-head {
  position: sticky; top: 0; z-index: 50;
  display: flex; align-items: center; justify-content: space-between; gap: 1.4rem;
  min-height: 68px; padding: 0 var(--lp-pad-x);
  background: rgba(238, 242, 241, .82);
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
  font-size: 1.14rem; font-weight: 780; letter-spacing: -.025em; color: var(--lp-ink) !important;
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
  font-size: .85rem; font-weight: 620; padding: .5rem .78rem; border-radius: 9px;
  transition: color .18s ease, background .18s ease;
}
.st-key-lp .sp-navlinks a::after {
  content: ""; position: absolute; left: .78rem; right: .78rem; bottom: .28rem; height: 2px;
  border-radius: 2px; background: var(--lp-slate);
  transform: scaleX(0); transform-origin: left; transition: transform .28s var(--lp-ease);
}
.st-key-lp .sp-navlinks a:hover { color: var(--lp-ink) !important; background: rgba(75, 114, 115, .08); }
.st-key-lp .sp-navlinks a:hover::after { transform: scaleX(1); }

.st-key-lp .sp-actions { display: flex; align-items: center; gap: .5rem; }
.st-key-lp .sp-actions a {
  text-decoration: none !important; font-size: .84rem; font-weight: 700; white-space: nowrap;
  padding: .58rem 1.05rem; border-radius: 11px;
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
  margin: 0 var(--lp-pad-x);
  padding: clamp(2.2rem, 4.4vw, 3.2rem) clamp(1.6rem, 4vw, 3.2rem) 0;
  display: grid; grid-template-columns: 1.04fr .96fr;
  column-gap: clamp(1.8rem, 4vw, 3rem); row-gap: clamp(1.6rem, 3.4vw, 2.4rem);
  align-items: center; color: #fff;
  background:
    radial-gradient(120% 120% at 88% 4%, rgba(134, 185, 177, .34), transparent 56%),
    radial-gradient(90% 100% at 0% 100%, rgba(75, 114, 115, .5), transparent 62%),
    linear-gradient(135deg, var(--lp-ink) 0%, var(--lp-ink-2) 52%, #11505a 100%);
  border-bottom: 1px solid rgba(134, 185, 177, .2);
  border-radius: 0 0 26px 26px;
  box-shadow: 0 30px 60px -42px rgba(4, 20, 32, .85);
  animation: lp-rise .75s var(--lp-ease) both;
}
.st-key-lp .sp-lp-hero::before {
  content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none;
  background-image: radial-gradient(rgba(134, 185, 177, .16) 1px, transparent 1px);
  background-size: 22px 22px;
  -webkit-mask-image: radial-gradient(120% 100% at 15% 0%, #000 0%, transparent 62%);
  mask-image: radial-gradient(120% 100% at 15% 0%, #000 0%, transparent 62%);
}
.st-key-lp .sp-lp-hero::after {
  content: ""; position: absolute; z-index: -1; right: -120px; top: -170px;
  width: 460px; height: 460px; border-radius: 50%; pointer-events: none;
  background: radial-gradient(circle, rgba(134, 185, 177, .4), transparent 68%);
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
  font-size: clamp(2.05rem, 3.6vw, 3rem); line-height: 1.06; text-wrap: balance;
}
.st-key-lp .sp-lp-hero h1 em {
  font-style: normal;
  background: linear-gradient(100deg, var(--lp-sage), #dff5f1 52%, var(--lp-sage));
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.st-key-lp .sp-lp-hero p.lede { margin: 0 0 1.5rem; max-width: 46ch; color: #b9d3d0; font-size: 1rem; line-height: 1.7; }
.st-key-lp .sp-lp-hero .cta { display: flex; flex-wrap: wrap; gap: .6rem; }
.st-key-lp .sp-lp-hero .cta a {
  display: inline-flex; align-items: center; gap: .45rem; text-decoration: none !important;
  font-size: .88rem; font-weight: 760; padding: .82rem 1.3rem; border-radius: 12px;
  transition: transform .22s var(--lp-ease), box-shadow .26s ease, background .2s ease;
}
.st-key-lp .sp-lp-hero .cta a.go {
  color: var(--lp-ink) !important; background: linear-gradient(135deg, var(--lp-sage), var(--lp-slate));
  box-shadow: 0 20px 34px -18px rgba(134, 185, 177, .9), inset 0 1px 0 rgba(255, 255, 255, .5);
}
.st-key-lp .sp-lp-hero .cta a.go:hover { transform: translateY(-3px); box-shadow: 0 26px 40px -18px rgba(134, 185, 177, 1); }
.st-key-lp .sp-lp-hero .cta a.see {
  color: #dbeeec !important; border: 1px solid rgba(134, 185, 177, .4); background: rgba(255, 255, 255, .04);
}
.st-key-lp .sp-lp-hero .cta a.see:hover { background: rgba(134, 185, 177, .16); border-color: rgba(134, 185, 177, .68); }

.st-key-lp .sp-assure { display: flex; flex-wrap: wrap; gap: .45rem; margin: 1.4rem 0 0; }
.st-key-lp .sp-assure span {
  display: inline-flex; align-items: center; gap: .38rem; font-size: .75rem; color: #cfe6e3;
  background: rgba(134, 185, 177, .12); border: 1px solid rgba(134, 185, 177, .26);
  border-radius: var(--lp-r-chip); padding: .34rem .76rem;
}

/* ---------- sparkline inside the lead card ---------- */
.st-key-lp .sp-spark { display: block; width: 100%; height: 34px; margin: .55rem 0 .2rem; }
.st-key-lp .sp-spark path.line {
  fill: none; stroke: var(--lp-slate); stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round;
  stroke-dasharray: 260; stroke-dashoffset: 260;
  animation: lp-draw 1.6s .5s var(--lp-ease) forwards;
}
.st-key-lp .sp-spark path.fill { fill: rgba(75, 114, 115, .1); }
.st-key-lp .sp-spark circle { fill: var(--lp-sage); stroke: #fff; stroke-width: 2; }

/* ---------- product mock-up (real catalogue data, injected by Python) */
.st-key-lp .sp-mock {
  background: linear-gradient(180deg, rgba(255, 255, 255, .12), rgba(255, 255, 255, .03));
  border: 1px solid rgba(134, 185, 177, .28); border-radius: 20px; padding: .85rem;
  box-shadow: 0 34px 66px -36px rgba(2, 12, 18, .95), inset 0 1px 0 rgba(255, 255, 255, .14);
  animation: lp-rise .85s .12s var(--lp-ease) both;
}
.st-key-lp .sp-mock .tbar { display: flex; align-items: center; gap: .35rem; padding: 0 .25rem .7rem; }
.st-key-lp .sp-mock .tbar i { width: 8px; height: 8px; border-radius: 50%; background: rgba(134, 185, 177, .45); }
.st-key-lp .sp-mock .tbar span {
  margin-left: auto; font-size: .6rem; font-weight: 740; letter-spacing: .11em;
  text-transform: uppercase; color: rgba(196, 222, 218, .66);
}
.st-key-lp .sp-mock .screen { background: var(--lp-card); border-radius: 14px; padding: .95rem 1.05rem 1rem; color: var(--lp-ink); }
.st-key-lp .sp-mock .screen-head {
  display: flex; align-items: center; justify-content: space-between; gap: .8rem;
  padding-bottom: .7rem; border-bottom: 1px solid var(--lp-line-soft);
}
.st-key-lp .sp-mock .screen-head b { font-size: .8rem; font-weight: 760; letter-spacing: -.01em; }
.st-key-lp .sp-mock .screen-head span {
  font-size: .6rem; font-weight: 760; letter-spacing: .08em; text-transform: uppercase;
  color: var(--lp-slate); background: #e6efee; border-radius: var(--lp-r-chip); padding: .22rem .58rem;
}
.st-key-lp .sp-mock .pick {
  display: flex; align-items: center; gap: .72rem; padding: .64rem .05rem;
  border-bottom: 1px solid var(--lp-line-soft);
  animation: lp-rise .55s var(--lp-ease) both;
}
.st-key-lp .sp-mock .pick:nth-of-type(2) { animation-delay: .18s; }
.st-key-lp .sp-mock .pick:nth-of-type(3) { animation-delay: .3s; }
.st-key-lp .sp-mock .pick:nth-of-type(4) { animation-delay: .42s; }
.st-key-lp .sp-mock .pick:last-of-type { border-bottom: none; }
.st-key-lp .sp-mock .pick .dot { width: 10px; height: 10px; border-radius: 50%; flex: none; }
.st-key-lp .sp-mock .pick .dot.safer { background: #2f7d63; box-shadow: 0 0 0 3px rgba(47, 125, 99, .16); }
.st-key-lp .sp-mock .pick .dot.target { background: #4b7273; box-shadow: 0 0 0 3px rgba(75, 114, 115, .18); }
.st-key-lp .sp-mock .pick .dot.ambitious { background: #40606b; box-shadow: 0 0 0 3px rgba(64, 96, 107, .18); }
.st-key-lp .sp-mock .pick .what { min-width: 0; }
.st-key-lp .sp-mock .pick .what b { display: block; font-size: .78rem; font-weight: 700; }
.st-key-lp .sp-mock .pick .what i { font-style: normal; font-size: .67rem; color: var(--lp-muted); }
.st-key-lp .sp-mock .pick .badge {
  margin-left: auto; font-size: .6rem; font-weight: 760; letter-spacing: .03em;
  padding: .2rem .55rem; border-radius: var(--lp-r-chip); white-space: nowrap;
}
.st-key-lp .sp-mock .pick .badge.safer { background: #e2f0ea; color: #2f7d63; }
.st-key-lp .sp-mock .pick .badge.target { background: #e6efee; color: var(--lp-slate); }
.st-key-lp .sp-mock .pick .badge.ambitious { background: #e4edf0; color: #40606b; }
.st-key-lp .sp-mock .screen-foot {
  display: flex; align-items: center; justify-content: space-between; gap: .6rem;
  margin-top: .8rem; padding-top: .72rem; border-top: 1px dashed var(--lp-line);
  font-size: .66rem; color: var(--lp-muted);
}
.st-key-lp .sp-mock .screen-foot b { color: var(--lp-slate); font-weight: 740; }

/* =========================================================== proof strip */
.st-key-lp .sp-proof {
  grid-column: 1 / -1;
  display: grid; grid-template-columns: repeat(4, 1fr);
  margin: clamp(1.7rem, 3.6vw, 2.6rem) calc(-1 * clamp(1.6rem, 4vw, 3.2rem)) 0;
  border-top: 1px solid rgba(134, 185, 177, .22);
  background: rgba(207, 214, 214, .05);
  -webkit-backdrop-filter: blur(6px); backdrop-filter: blur(6px);
}
.st-key-lp .sp-proof .cell {
  position: relative; padding: 1.05rem clamp(1.1rem, 2.4vw, 1.6rem) 1.15rem;
  border-right: 1px solid rgba(134, 185, 177, .14);
  transition: background .25s ease;
}
.st-key-lp .sp-proof .cell:last-child { border-right: none; }
.st-key-lp .sp-proof .cell:hover { background: rgba(134, 185, 177, .08); }
.st-key-lp .sp-proof .cell::before {
  content: ""; position: absolute; left: 0; right: 0; top: -1px; height: 2px;
  background: linear-gradient(90deg, var(--lp-sage), transparent);
  transform: scaleX(0); transform-origin: left; transition: transform .4s var(--lp-ease);
}
.st-key-lp .sp-proof .cell:hover::before { transform: scaleX(1); }
.st-key-lp .sp-proof .cell b {
  display: block; font-size: clamp(1.3rem, 2vw, 1.6rem); font-weight: 800; letter-spacing: -.035em;
  color: #fff; line-height: 1.05;
}
.st-key-lp .sp-proof .cell b em { font-style: normal; color: var(--lp-sage); }
.st-key-lp .sp-proof .cell span { display: block; margin-top: .32rem; font-size: .73rem; font-weight: 600; color: #9dbfbc; }

/* =========================================================== sections */
.st-key-lp .sp-sec { padding: var(--lp-rhythm) var(--lp-pad-x) 0; }
.st-key-lp .sp-kicker {
  display: inline-flex; align-items: center; gap: .55rem; margin: 0 0 .75rem;
  font-size: .66rem; font-weight: 780; letter-spacing: .17em; text-transform: uppercase;
  color: var(--lp-slate);
}
.st-key-lp .sp-kicker::before { content: ""; width: 22px; height: 1px; background: var(--lp-sage); }
.st-key-lp .sp-title {
  margin: 0 0 .8rem; max-width: 30ch; color: var(--lp-ink);
  font-size: clamp(1.55rem, 2.6vw, 2.05rem); font-weight: 790; letter-spacing: -.028em; line-height: 1.13;
  text-wrap: balance;
}
.st-key-lp .sp-lede { margin: 0; max-width: 58ch; color: #4a6467; font-size: .96rem; line-height: 1.7; }

/* ---------- how it works: connected step track */
.st-key-lp .sp-flow { position: relative; display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.1rem; margin-top: 2rem; }
.st-key-lp .sp-flow::before {
  content: ""; position: absolute; top: 35px; left: 8%; right: 8%; height: 2px; z-index: 0;
  background: linear-gradient(90deg, transparent, var(--lp-pale), transparent);
}
.st-key-lp .sp-flow .item {
  position: relative; z-index: 1; background: var(--lp-card); border: 1px solid var(--lp-line);
  border-radius: var(--lp-r-card); padding: 1.35rem 1.4rem 1.45rem; box-shadow: var(--lp-shadow-1);
  transition: transform .3s var(--lp-ease), box-shadow .32s ease, border-color .3s ease;
  animation: lp-rise .7s var(--lp-ease) both;
}
.st-key-lp .sp-flow .item:nth-child(2) { animation-delay: .1s; }
.st-key-lp .sp-flow .item:nth-child(3) { animation-delay: .2s; }
.st-key-lp .sp-flow .item:hover { transform: translateY(-6px); box-shadow: var(--lp-shadow-2); border-color: var(--lp-sage); }
.st-key-lp .sp-flow .pin {
  width: 42px; height: 42px; border-radius: 13px; display: grid; place-items: center;
  margin-bottom: 1rem; font-size: .92rem; font-weight: 800; color: var(--lp-slate);
  background: #eaf3f1; border: 1px solid #d3e5e2;
  box-shadow: inset 0 1px 0 #fff, 0 10px 18px -14px rgba(75, 114, 115, .9);
  transition: background .3s ease, color .3s ease, transform .3s var(--lp-ease);
}
.st-key-lp .sp-flow .item:hover .pin { background: linear-gradient(140deg, var(--lp-sage), var(--lp-slate)); color: var(--lp-ink); transform: scale(1.06); }
.st-key-lp .sp-flow h3 { margin: 0 0 .45rem; font-size: 1.02rem; font-weight: 740; letter-spacing: -.012em; color: var(--lp-ink); }
.st-key-lp .sp-flow p { margin: 0; font-size: .85rem; line-height: 1.62; color: #4a6467; }

/* ---------- catalogue snapshot: countries + fields + cost */
.st-key-lp .sp-snapshot { display: grid; grid-template-columns: 1.15fr 1.15fr .8fr; gap: 1.1rem; margin-top: 2rem; }
.st-key-lp .sp-snapshot .card {
  background: var(--lp-card); border: 1px solid var(--lp-line); border-radius: var(--lp-r-card);
  padding: 1.15rem 1.25rem 1.25rem; box-shadow: var(--lp-shadow-1);
  transition: transform .28s var(--lp-ease), box-shadow .3s ease;
}
.st-key-lp .sp-snapshot .card:hover { transform: translateY(-4px); box-shadow: var(--lp-shadow-2); }
.st-key-lp .sp-snapshot .cap {
  font-size: .62rem; font-weight: 780; letter-spacing: .15em; text-transform: uppercase;
  color: var(--lp-muted); margin: 0 0 .8rem;
}
.st-key-lp .sp-snapshot .chips { display: flex; flex-wrap: wrap; gap: .4rem; }
.st-key-lp .sp-snapshot .chips span {
  font-size: .76rem; font-weight: 640; color: var(--lp-ink-2); background: #eef5f4;
  border: 1px solid #dbe9e7; border-radius: var(--lp-r-chip); padding: .3rem .72rem;
  transition: background .22s ease, border-color .22s ease, transform .22s var(--lp-ease);
}
.st-key-lp .sp-snapshot .chips span:hover { background: #e0eeec; border-color: var(--lp-sage); transform: translateY(-2px); }
.st-key-lp .sp-snapshot .range b {
  display: block; font-size: 1.34rem; font-weight: 800; letter-spacing: -.03em; color: var(--lp-ink);
  line-height: 1.1;
}
.st-key-lp .sp-snapshot .range .meter {
  height: 6px; border-radius: 99px; margin: .65rem 0 .5rem; overflow: hidden;
  background: linear-gradient(90deg, #86b9b1, #4b7273);
  transform-origin: left; animation: lp-grow .9s .3s var(--lp-ease) both;
}
.st-key-lp .sp-snapshot .range span { display: block; margin-top: .3rem; font-size: .73rem; color: var(--lp-muted); line-height: 1.5; }

/* ---------- what you get: bento grid */
.st-key-lp .sp-bento { display: grid; grid-template-columns: repeat(6, 1fr); gap: 1.1rem; margin-top: 2rem; }
.st-key-lp .sp-bento .tile {
  position: relative; overflow: hidden; grid-column: span 2;
  background: var(--lp-card); border: 1px solid var(--lp-line); border-radius: var(--lp-r-card);
  padding: 1.4rem 1.45rem 1.5rem; box-shadow: var(--lp-shadow-1);
  transition: transform .3s var(--lp-ease), box-shadow .32s ease, border-color .3s ease;
}
.st-key-lp .sp-bento .tile.wide { grid-column: span 3; }
.st-key-lp .sp-bento .tile:hover { transform: translateY(-5px); box-shadow: var(--lp-shadow-2); border-color: var(--lp-sage); }
.st-key-lp .sp-bento .tile::before {
  content: ""; position: absolute; inset: 0 0 auto 0; height: 2px;
  background: linear-gradient(90deg, var(--lp-sage), var(--lp-slate));
  transform: scaleX(0); transform-origin: left; transition: transform .45s var(--lp-ease);
}
.st-key-lp .sp-bento .tile:hover::before { transform: scaleX(1); }
.st-key-lp .sp-bento .icon {
  width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; margin-bottom: .9rem;
  background: #eaf3f1; border: 1px solid #d3e5e2; color: var(--lp-slate);
  transition: background .3s ease, color .3s ease;
}
.st-key-lp .sp-bento .icon svg { width: 20px; height: 20px; display: block; }
.st-key-lp .sp-bento .icon svg * { stroke-width: 1.7; }
.st-key-lp .sp-bento .tile:hover .icon { background: #e0eeec; color: var(--lp-ink-2); }
.st-key-lp .sp-bento h4 { margin: 0 0 .4rem; font-size: .95rem; font-weight: 740; letter-spacing: -.012em; color: var(--lp-ink); }
.st-key-lp .sp-bento p { margin: 0; font-size: .83rem; line-height: 1.62; color: #4a6467; }
.st-key-lp .sp-bento .tile.feature {
  grid-column: span 3; display: grid; grid-template-columns: auto 1fr; gap: 1.05rem; align-items: start;
  background: linear-gradient(135deg, var(--lp-ink) 0%, var(--lp-ink-2) 100%); border-color: transparent;
}
.st-key-lp .sp-bento .tile.feature h4 { color: #fff; }
.st-key-lp .sp-bento .tile.feature p { color: #b9d3d0; }
.st-key-lp .sp-bento .tile.feature .icon { background: rgba(134, 185, 177, .16); border-color: rgba(134, 185, 177, .34); color: var(--lp-sage); margin-bottom: 0; }

/* =========================================================== sign in */
.st-key-lp_auth {
  margin: var(--lp-rhythm) var(--lp-pad-x) 0;
  padding: clamp(1.6rem, 3vw, 2.4rem) clamp(1.4rem, 3vw, 2.4rem) 1.3rem;
  background: var(--lp-card); border: 1px solid var(--lp-line); border-radius: var(--lp-r-panel);
  box-shadow: var(--lp-shadow-2);
}
.st-key-lp_auth .intro { position: sticky; top: 92px; }
.st-key-lp_auth .title {
  margin: 0 0 .6rem; font-size: clamp(1.4rem, 2.2vw, 1.62rem); font-weight: 790;
  letter-spacing: -.026em; color: var(--lp-ink);
}
.st-key-lp_auth .lede { margin: 0 0 1.25rem; max-width: 40ch; font-size: .9rem; line-height: 1.68; color: #4a6467; }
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

/* =========================================================== closing cta */
.st-key-lp .sp-outro {
  position: relative; overflow: hidden;
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;
  gap: 1.6rem; margin: var(--lp-rhythm) var(--lp-pad-x) 0;
  padding: clamp(1.9rem, 4vw, 2.5rem) clamp(1.6rem, 4vw, 2.6rem);
  border-radius: var(--lp-r-panel); color: #fff;
  background:
    radial-gradient(110% 120% at 90% 0%, rgba(134, 185, 177, .34), transparent 58%),
    linear-gradient(135deg, var(--lp-ink) 0%, var(--lp-ink-2) 58%, #12525c 100%);
  box-shadow: 0 34px 64px -40px rgba(4, 20, 32, .9);
}
.st-key-lp .sp-outro h2 { margin: 0 0 .5rem; font-size: clamp(1.35rem, 2.2vw, 1.62rem); font-weight: 790; letter-spacing: -.024em; }
.st-key-lp .sp-outro p { margin: 0; max-width: 50ch; font-size: .88rem; line-height: 1.62; color: #b9d3d0; }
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
  text-decoration: none !important; font-size: .8rem; color: #4a6467 !important;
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
.st-key-lp 0%, .st-key-lp 100% { transform: translate3d(0, 0, 0) scale(1); }
.st-key-lp 50% { transform: translate3d(-16px, 20px, 0) scale(1.07); }
}
@keyframes lp-grow {
  from { transform: scaleX(.08); }
  to   { transform: scaleX(1); }
}
@keyframes lp-draw {
  to { stroke-dashoffset: 0; }
}
@keyframes lp-ping {
.st-key-lp 0% { box-shadow: 0 0 0 0 rgba(134, 185, 177, .75); }
.st-key-lp 70% { box-shadow: 0 0 0 9px rgba(134, 185, 177, 0); }
.st-key-lp 100% { box-shadow: 0 0 0 0 rgba(134, 185, 177, 0); }
}

@media (prefers-reduced-motion: reduce) {
  .st-key-lp *, .st-key-lp *::before, .st-key-lp *::after,
.st-key-lp_auth *, .st-key-lp_auth *::before {
    animation: none !important; transition: none !important;
  }
}

/* =========================================================== responsive */
@media (max-width: 1040px) {
.st-key-lp .sp-lp-hero { grid-template-columns: 1fr; }
.st-key-lp .sp-mock { max-width: 540px; }
.st-key-lp .sp-proof { grid-template-columns: repeat(2, 1fr); }
.st-key-lp .sp-bento .tile, .st-key-lp .sp-bento .tile.wide, .st-key-lp .sp-bento .tile.feature { grid-column: span 6; }
}
@media (max-width: 860px) {
.st-key-lp .sp-navlinks { display: none; }
.st-key-lp .sp-proof .cell:nth-child(2) { border-right: none; }
.st-key-lp .sp-proof .cell:nth-child(1), .st-key-lp .sp-proof .cell:nth-child(2) { border-bottom: 1px solid rgba(134, 185, 177, .14); }
.st-key-lp .sp-flow, .st-key-lp .sp-snapshot { grid-template-columns: 1fr; }
.st-key-lp .sp-flow::before { display: none; }
.st-key-lp .sp-foot { grid-template-columns: 1fr 1fr; }
.st-key-lp_auth .intro { position: static; }
}
</style>
"""
