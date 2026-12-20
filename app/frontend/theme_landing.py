"""Public first-page stylesheet for StudyPath.

Kept in its own module so the landing page can be redesigned without touching
the signed-in application's theme. Everything here is scoped under
`.st-key-lp` / `.st-key-lp_auth` (the `st.container(key=...)` wrappers used by
`render_landing()`), so it can never bleed into the workspace pages.
"""
from __future__ import annotations

LANDING_CSS = """
<style>
/* ---------- landing shell ---------- */
.st-key-lp {
  background: var(--sp-bg);
}
.st-key-lp .block-container,
.block-container:has(.sp-lp) {
  max-width: 1180px !important;
  padding-top: 0 !important;
  padding-bottom: 0 !important;
}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarNavCollapseIcon"] { display: none !important; }
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stMainMenu"],
[data-testid="stAppDeployButton"], .stAppDeployButton { display: none !important; }
.st-key-lp [data-testid="stVerticalBlock"] { gap: 0 !important; }

/* ---------- header ---------- */
.sp-site-head {
  position: sticky; top: 0; z-index: 60;
  display: flex; align-items: center; justify-content: space-between; gap: 1.5rem;
  background: rgba(238,242,241,.86); backdrop-filter: blur(14px) saturate(1.3);
  border-bottom: 1px solid var(--sp-line);
  padding: .85rem 0;
}
.sp-site-head::after {
  content: ""; position: absolute; left: 0; right: 0; bottom: -1px; height: 1px;
  background: linear-gradient(90deg, transparent, rgba(75,114,115,.45), transparent);
  opacity: .7;
}
.sp-site-logo {
  display: flex; align-items: center; gap: .62rem; text-decoration: none !important;
  font-size: 1.16rem; font-weight: 780; color: var(--sp-ink) !important; letter-spacing: -.025em;
}
.sp-site-logo .mark {
  width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center;
  background: linear-gradient(140deg, #86b9b1, #4b7273); color: #041420;
  font-size: .86rem; font-weight: 800;
  box-shadow: 0 10px 20px -10px rgba(75,114,115,.9), inset 0 1px 0 rgba(255,255,255,.45);
  transition: transform .35s cubic-bezier(.2,.8,.2,1);
}
.sp-site-logo:hover .mark { transform: rotate(-8deg) scale(1.06); }

.sp-site-nav { display: flex; align-items: center; gap: .2rem; }
.sp-site-nav a {
  position: relative; text-decoration: none !important; color: var(--sp-ink-2) !important;
  font-size: .855rem; font-weight: 600; padding: .5rem .8rem; border-radius: 9px;
  transition: color .18s ease, background .18s ease;
}
.sp-site-nav a::after {
  content: ""; position: absolute; left: .8rem; right: .8rem; bottom: .3rem; height: 2px;
  border-radius: 2px; background: var(--sp-brand); transform: scaleX(0);
  transform-origin: left; transition: transform .26s cubic-bezier(.2,.8,.2,1);
}
.sp-site-nav a:hover { color: var(--sp-ink) !important; background: rgba(75,114,115,.07); }
.sp-site-nav a:hover::after { transform: scaleX(1); }

.sp-site-cta { display: flex; align-items: center; gap: .5rem; }
.sp-site-cta a {
  text-decoration: none !important; font-size: .84rem; font-weight: 700;
  padding: .56rem 1.05rem; border-radius: 10px; white-space: nowrap;
  transition: transform .18s ease, box-shadow .24s ease, background .2s ease, color .2s ease;
}
.sp-site-cta a.ghost { color: var(--sp-ink-2) !important; border: 1px solid var(--sp-line); background: transparent; }
.sp-site-cta a.ghost:hover { color: var(--sp-ink) !important; border-color: var(--sp-sage); background: var(--sp-brand-soft); }
.sp-site-cta a.solid {
  color: #fff !important; background: linear-gradient(135deg, #4b7273, #6a9793);
  box-shadow: 0 14px 26px -14px rgba(4,20,32,.85), inset 0 1px 0 rgba(255,255,255,.28);
}
.sp-site-cta a.solid:hover { transform: translateY(-2px); box-shadow: 0 20px 30px -14px rgba(4,20,32,.95); }

/* ---------- generic sections ---------- */
.sp-lp { padding: 0; }
.sp-lp-sec { max-width: 1180px; margin: 0 auto; padding: 4.6rem 0 0; }
.sp-lp-kicker {
  font-size: .66rem; font-weight: 780; letter-spacing: .17em; text-transform: uppercase;
  color: var(--sp-slate); margin: 0 0 .7rem;
}
.sp-lp-title {
  font-size: 2.05rem; font-weight: 790; line-height: 1.14; letter-spacing: -.025em;
  color: var(--sp-ink); margin: 0 0 .85rem; max-width: 34ch;
}
.sp-lp-lede { font-size: 1rem; line-height: 1.7; color: var(--sp-ink-2); max-width: 62ch; margin: 0; }

/* ---------- hero ---------- */
.sp-lp-hero {
  position: relative; overflow: hidden;
  border-radius: 26px; margin-top: 1.4rem;
  padding: 3.2rem 3rem 3.4rem;
  display: grid; grid-template-columns: 1.02fr .98fr; gap: 2.6rem; align-items: center;
  background: linear-gradient(135deg, #041420 0%, #042631 46%, #1c5157 100%);
  box-shadow: 0 40px 80px -44px rgba(4,20,32,.95);
  color: #fff;
  animation: sp-rise .8s cubic-bezier(.2,.8,.2,1) both;
}
.sp-lp-hero::before,
.sp-lp-hero::after {
  content: ""; position: absolute; border-radius: 50%; pointer-events: none;
}
.sp-lp-hero::before {
  right: -120px; top: -160px; width: 460px; height: 460px;
  background: radial-gradient(circle, rgba(134,185,177,.44), transparent 68%);
  animation: sp-float 16s ease-in-out infinite;
}
.sp-lp-hero::after {
  left: -110px; bottom: -190px; width: 380px; height: 380px;
  background: radial-gradient(circle, rgba(75,114,115,.55), transparent 68%);
  animation: sp-float 13s ease-in-out infinite reverse;
}
.sp-lp-hero > * { position: relative; z-index: 1; }
.sp-lp-hero .eyebrow {
  display: inline-flex; align-items: center; gap: .5rem;
  font-size: .66rem; font-weight: 780; letter-spacing: .17em; text-transform: uppercase;
  color: var(--sp-sage); margin: 0 0 1rem;
}
.sp-lp-hero .eyebrow::before {
  content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--sp-sage);
  box-shadow: 0 0 0 0 rgba(134,185,177,.7); animation: sp-pulse 2.4s infinite;
}
.sp-lp-hero h1 {
  font-size: clamp(2.1rem, 3.4vw, 3.1rem); line-height: 1.07; font-weight: 800;
  letter-spacing: -.035em; color: #fff; margin: 0 0 1.05rem;
}
.sp-lp-hero h1 .accent {
  background: linear-gradient(100deg, #86b9b1, #d9f2ee 55%, #86b9b1);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.sp-lp-hero p { color: #b9d2cf; font-size: 1.02rem; line-height: 1.72; margin: 0 0 1.5rem; max-width: 47ch; }
.sp-lp-hero .cta-row { display: flex; align-items: center; gap: .65rem; flex-wrap: wrap; }
.sp-lp-hero .cta-row a { text-decoration: none !important; }
.sp-lp-hero .cta-row a.primary {
  display: inline-flex; align-items: center; gap: .5rem;
  background: linear-gradient(135deg, #86b9b1, #4b7273);
  color: #041420 !important; font-size: .89rem; font-weight: 780;
  padding: .8rem 1.3rem; border-radius: 12px;
  box-shadow: 0 18px 32px -16px rgba(134,185,177,.85), inset 0 1px 0 rgba(255,255,255,.5);
  transition: transform .22s cubic-bezier(.2,.8,.2,1), box-shadow .26s ease;
}
.sp-lp-hero .cta-row a.primary:hover { transform: translateY(-3px); box-shadow: 0 26px 38px -16px rgba(134,185,177,.95); }
.sp-lp-hero .cta-row a.secondary {
  display: inline-flex; align-items: center; gap: .5rem;
  color: #dcefed !important; font-size: .89rem; font-weight: 650;
  padding: .8rem 1.15rem; border-radius: 12px;
  border: 1px solid rgba(134,185,177,.38); background: rgba(255,255,255,.05);
  transition: background .2s ease, border-color .2s ease;
}
.sp-lp-hero .cta-row a.secondary:hover { background: rgba(134,185,177,.15); border-color: rgba(134,185,177,.62); }
.sp-lp-hero .hero-note {
  display: flex; align-items: center; gap: .55rem; flex-wrap: wrap;
  margin: 1.45rem 0 0; font-size: .76rem; color: #93b3b1;
}
.sp-lp-hero .hero-note span {
  display: inline-flex; align-items: center; gap: .38rem;
  background: rgba(134,185,177,.11); border: 1px solid rgba(134,185,177,.24);
  padding: .32rem .7rem; border-radius: 99px; color: #cfe6e3;
}

/* ---------- hero product mock-up ---------- */
.sp-mock {
  background: linear-gradient(180deg, rgba(255,255,255,.1), rgba(255,255,255,.04));
  border: 1px solid rgba(134,185,177,.26); border-radius: 20px; padding: .9rem;
  box-shadow: 0 30px 60px -34px rgba(2,12,18,.9), inset 0 1px 0 rgba(255,255,255,.12);
  animation: sp-rise .9s .12s cubic-bezier(.2,.8,.2,1) both;
}
.sp-mock .bar-crumbs {
  display: flex; align-items: center; gap: .38rem; padding: 0 .3rem .7rem;
}
.sp-mock .bar-crumbs i {
  width: 8px; height: 8px; border-radius: 50%; background: rgba(134,185,177,.42);
  display: inline-block;
}
.sp-mock .bar-crumbs span {
  margin-left: auto; font-size: .62rem; letter-spacing: .1em; text-transform: uppercase;
  color: rgba(190,215,212,.62); font-weight: 700;
}
.sp-mock .sheet {
  background: #ffffff; border-radius: 14px; padding: 1rem 1.05rem; color: var(--sp-ink);
}
.sp-mock .sheet-head {
  display: flex; align-items: center; justify-content: space-between; gap: .8rem;
  padding-bottom: .7rem; border-bottom: 1px solid var(--sp-line-2); margin-bottom: .3rem;
}
.sp-mock .sheet-head b { font-size: .8rem; font-weight: 760; }
.sp-mock .sheet-head span {
  font-size: .6rem; font-weight: 740; letter-spacing: .09em; text-transform: uppercase;
  color: var(--sp-brand); background: var(--sp-brand-soft); border-radius: 99px;
  padding: .2rem .55rem;
}
.sp-mock .pick {
  display: flex; align-items: center; gap: .7rem; padding: .62rem .1rem;
  border-bottom: 1px solid var(--sp-line-2);
  animation: sp-rise .55s cubic-bezier(.2,.8,.2,1) both;
}
.sp-mock .pick:last-child { border-bottom: none; }
.sp-mock .pick:nth-child(2) { animation-delay: .18s; }
.sp-mock .pick:nth-child(3) { animation-delay: .3s; }
.sp-mock .pick:nth-child(4) { animation-delay: .42s; }
.sp-mock .pick .dot {
  width: 11px; height: 11px; border-radius: 50%; flex: none;
  box-shadow: 0 0 0 3px rgba(47,125,99,.16);
}
.sp-mock .pick .dot.g { background: var(--sp-green); }
.sp-mock .pick .dot.a { background: #b8862b; box-shadow: 0 0 0 3px rgba(184,134,43,.18); }
.sp-mock .pick .dot.r { background: var(--sp-red); box-shadow: 0 0 0 3px rgba(162,59,50,.15); }
.sp-mock .pick .txt { min-width: 0; }
.sp-mock .pick .txt b { display: block; font-size: .77rem; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sp-mock .pick .txt i { font-style: normal; font-size: .66rem; color: var(--sp-ink-3); }
.sp-mock .pick .tag {
  margin-left: auto; font-size: .6rem; font-weight: 760; letter-spacing: .04em;
  padding: .18rem .5rem; border-radius: 99px; white-space: nowrap;
}
.sp-mock .pick .tag.g { background: var(--sp-green-soft); color: var(--sp-green); }
.sp-mock .pick .tag.a { background: var(--sp-amber-soft); color: var(--sp-amber); }
.sp-mock .pick .tag.r { background: var(--sp-red-soft); color: var(--sp-red); }
.sp-mock .sheet-foot {
  display: flex; align-items: center; justify-content: space-between; gap: .6rem;
  margin-top: .75rem; padding-top: .7rem; border-top: 1px dashed var(--sp-line);
  font-size: .65rem; color: var(--sp-ink-3);
}
.sp-mock .sheet-foot b { color: var(--sp-brand); font-weight: 740; }

/* ---------- stat strip ---------- */
.sp-strip {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: .9rem; margin-top: 1.1rem;
}
.sp-strip .card {
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: 16px;
  padding: 1.15rem 1.25rem; box-shadow: var(--sp-shadow);
  transition: transform .28s cubic-bezier(.2,.8,.2,1), box-shadow .3s ease, border-color .3s ease;
}
.sp-strip .card:hover { transform: translateY(-4px); box-shadow: 0 22px 40px -24px rgba(4,20,32,.4); border-color: var(--sp-sage); }
.sp-strip .card b {
  display: block; font-size: 1.62rem; font-weight: 800; letter-spacing: -.03em;
  color: var(--sp-ink); line-height: 1.1;
}
.sp-strip .card b em { font-style: normal; color: var(--sp-brand); }
.sp-strip .card span {
  display: block; margin-top: .28rem; font-size: .76rem; font-weight: 650;
  color: var(--sp-ink-3); letter-spacing: .02em;
}

/* ---------- step cards ---------- */
.sp-steps-wrap { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-top: 1.6rem; }
.sp-stepcard {
  position: relative; overflow: hidden; background: var(--sp-surface);
  border: 1px solid var(--sp-line); border-radius: 18px; padding: 1.5rem 1.45rem 1.55rem;
  box-shadow: var(--sp-shadow);
  transition: transform .3s cubic-bezier(.2,.8,.2,1), box-shadow .34s ease, border-color .3s ease;
}
.sp-stepcard:hover { transform: translateY(-6px); box-shadow: 0 30px 54px -30px rgba(4,20,32,.42); border-color: var(--sp-sage); }
.sp-stepcard::before {
  content: ""; position: absolute; inset: 0 0 auto 0; height: 3px;
  background: linear-gradient(90deg, #86b9b1, #4b7273); transform: scaleX(0);
  transform-origin: left; transition: transform .4s cubic-bezier(.2,.8,.2,1);
}
.sp-stepcard:hover::before { transform: scaleX(1); }
.sp-stepcard .num {
  width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center;
  background: linear-gradient(140deg, #e6efee, #d5e6e3); color: var(--sp-brand);
  font-weight: 800; font-size: .9rem; margin-bottom: .95rem;
  border: 1px solid #cfe1de;
}
.sp-stepcard h3 { font-size: 1.06rem; font-weight: 740; margin: 0 0 .5rem; color: var(--sp-ink); letter-spacing: -.01em; }
.sp-stepcard p { font-size: .86rem; color: var(--sp-ink-2); line-height: 1.62; margin: 0; }

/* ---------- feature grid ---------- */
.sp-featgrid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem; margin-top: 2rem; }
.sp-feature {
  display: flex; gap: .95rem; padding: 1.3rem 1.35rem; background: var(--sp-surface);
  border: 1px solid var(--sp-line); border-radius: 16px; box-shadow: var(--sp-shadow);
  transition: transform .28s cubic-bezier(.2,.8,.2,1), box-shadow .32s ease, border-color .3s ease;
}
.sp-feature:hover { transform: translateY(-4px); box-shadow: 0 24px 44px -28px rgba(4,20,32,.4); border-color: var(--sp-sage); }
.sp-feature .ic {
  width: 40px; height: 40px; border-radius: 12px; flex: none; display: grid; place-items: center;
  background: linear-gradient(140deg, #e6efee, #d5e6e3); color: var(--sp-brand);
  font-size: 1.02rem; border: 1px solid #cfe1de;
}
.sp-feature b { display: block; font-size: .93rem; font-weight: 740; color: var(--sp-ink); margin-bottom: .22rem; }
.sp-feature span { font-size: .83rem; color: var(--sp-ink-2); line-height: 1.6; }

/* ---------- sign-in band ---------- */
.sp-auth-band {
  display: grid; grid-template-columns: 1fr 1fr; gap: 2.4rem; align-items: start;
  margin-top: 5rem; padding: 2.4rem 2.4rem 2.2rem;
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: 22px;
  box-shadow: 0 30px 60px -40px rgba(4,20,32,.35);
}
.sp-auth-band .demo-hint {
  background: var(--sp-brand-soft); border: 1px dashed var(--sp-sage); border-radius: 12px;
  padding: .8rem 1rem; font-size: .8rem; color: var(--sp-ink-2); line-height: 1.55;
}
.sp-auth-band .demo-hint b { color: var(--sp-brand); }
.sp-auth-band h2 { font-size: 1.55rem; font-weight: 780; letter-spacing: -.02em; margin: 0 0 .55rem; }
.sp-auth-band p.lede { font-size: .92rem; color: var(--sp-ink-2); line-height: 1.68; margin: 0 0 1.3rem; max-width: 42ch; }

/* ---------- quote ---------- */
.sp-quote {
  margin-top: 5rem; padding: 2.6rem 2.8rem; border-radius: 22px;
  background: linear-gradient(135deg, #041420 0%, #042631 55%, #1c5157 100%);
  color: #fff; position: relative; overflow: hidden;
}
.sp-quote::after {
  content: ""; position: absolute; right: -80px; top: -90px; width: 300px; height: 300px;
  border-radius: 50%; background: radial-gradient(circle, rgba(134,185,177,.32), transparent 68%);
}
.sp-quote p {
  position: relative; z-index: 1; font-size: 1.32rem; line-height: 1.5; font-weight: 620;
  letter-spacing: -.015em; margin: 0 0 1rem; max-width: 42ch; color: #eaf6f4;
}
.sp-quote span { position: relative; z-index: 1; font-size: .76rem; color: #93b3b1; }

/* ---------- CTA + footer ---------- */
.sp-cta-final {
  display: flex; align-items: center; justify-content: space-between; gap: 1.6rem; flex-wrap: wrap;
  margin-top: 5rem; padding: 2.2rem 2.4rem; border-radius: 22px;
  background: linear-gradient(135deg, #4b7273, #2e5a5c);
  box-shadow: 0 26px 50px -32px rgba(4,20,32,.65);
}
.sp-cta-final h2 { font-size: 1.5rem; font-weight: 780; letter-spacing: -.02em; color: #fff; margin: 0 0 .4rem; }
.sp-cta-final p { font-size: .88rem; color: #cfe4e2; margin: 0; max-width: 52ch; line-height: 1.6; }
.sp-cta-final a {
  text-decoration: none !important; background: #eef2f1; color: #042631 !important;
  font-size: .89rem; font-weight: 780; padding: .85rem 1.4rem; border-radius: 12px;
  display: inline-flex; align-items: center; gap: .5rem; white-space: nowrap;
  transition: transform .2s cubic-bezier(.2,.8,.2,1), box-shadow .26s ease;
  box-shadow: 0 14px 26px -14px rgba(2,12,18,.7);
}
.sp-cta-final a:hover { transform: translateY(-3px); box-shadow: 0 22px 34px -16px rgba(2,12,18,.85); }

.sp-site-foot {
  margin-top: 5rem; border-top: 1px solid var(--sp-line); padding: 2.4rem 0 2.2rem;
  display: grid; grid-template-columns: 1.4fr 1fr 1fr 1fr; gap: 2rem;
}
.sp-site-foot .brand { font-size: 1.05rem; font-weight: 780; letter-spacing: -.02em; margin-bottom: .5rem; display: flex; align-items: center; gap: .5rem; }
.sp-site-foot .brand em { font-style: normal; color: var(--sp-brand); }
.sp-site-foot p { font-size: .78rem; color: var(--sp-ink-3); line-height: 1.66; margin: 0; max-width: 30ch; }
.sp-site-foot .fh {
  font-size: .65rem; font-weight: 780; letter-spacing: .15em; text-transform: uppercase;
  color: var(--sp-ink-3); margin: 0 0 .8rem;
}
.sp-site-foot ul { list-style: none !important; margin: 0 !important; padding: 0 !important; }
.st-key-lp .sp-site-foot ul li { padding-left: 0 !important; margin-left: 0 !important; }
.sp-site-foot li { margin-bottom: .5rem; list-style: none; }
.sp-site-foot li a {
  text-decoration: none !important; font-size: .8rem; color: var(--sp-ink-2) !important;
  transition: color .16s ease, padding-left .2s ease;
}
.sp-site-foot li a:hover { color: var(--sp-brand) !important; padding-left: .22rem; }
.sp-foot-base {
  border-top: 1px solid var(--sp-line); padding: 1.1rem 0 2.4rem; display: flex;
  align-items: center; justify-content: space-between; gap: 1rem; flex-wrap: wrap;
  font-size: .72rem; color: var(--sp-ink-3);
}

/* ---------- motion ---------- */
@keyframes sp-rise {
  from { opacity: 0; transform: translateY(18px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes sp-float {
  0%, 100% { transform: translate3d(0,0,0) scale(1); }
  50%      { transform: translate3d(-14px, 18px, 0) scale(1.08); }
}
@keyframes sp-pulse {
  0%   { box-shadow: 0 0 0 0 rgba(134,185,177,.75); }
  70%  { box-shadow: 0 0 0 9px rgba(134,185,177,0); }
  100% { box-shadow: 0 0 0 0 rgba(134,185,177,0); }
}
.sp-reveal { animation: sp-rise .7s cubic-bezier(.2,.8,.2,1) both; }
.sp-reveal .sp-stepcard:nth-child(2) { animation-delay: .1s; }
.sp-reveal .sp-stepcard:nth-child(3) { animation-delay: .2s; }
[id] { scroll-margin-top: 96px; }   /* anchors land below the sticky header */

/* ---------- coverage strip ---------- */
.sp-coverage {
  display: grid; grid-template-columns: 1fr 1fr .8fr; gap: 1.1rem; margin-top: 1.8rem;
}
.sp-coverage .cov-col {
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: 16px;
  padding: 1.15rem 1.25rem; box-shadow: var(--sp-shadow);
}
.sp-coverage .fh {
  font-size: .63rem; font-weight: 780; letter-spacing: .15em; text-transform: uppercase;
  color: var(--sp-ink-3); margin: 0 0 .75rem;
}
.sp-coverage .chips { display: flex; flex-wrap: wrap; gap: .38rem; }
.sp-coverage .chips span {
  font-size: .76rem; font-weight: 620; color: var(--sp-brand); background: var(--sp-brand-soft);
  border: 1px solid #cfe1de; border-radius: 99px; padding: .28rem .72rem;
}
.sp-coverage .cov-fact b {
  display: block; font-size: 1.24rem; font-weight: 800; letter-spacing: -.02em; color: var(--sp-ink);
}
.sp-coverage .cov-fact span { display: block; margin-top: .22rem; font-size: .74rem; color: var(--sp-ink-3); }

/* ---------- sign-in panel ---------- */
.st-key-lp_auth {
  margin-top: 3.4rem; padding: 2.1rem 2.2rem 1.6rem;
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: 22px;
  box-shadow: 0 30px 60px -42px rgba(4,20,32,.38);
}
.st-key-lp_auth .sp-auth-title {
  font-size: 1.62rem; font-weight: 790; letter-spacing: -.025em; color: var(--sp-ink);
  margin: 0 0 .6rem;
}
.st-key-lp_auth .sp-auth-lede {
  font-size: .92rem; line-height: 1.68; color: var(--sp-ink-2); margin: 0 0 1.2rem;
  max-width: 40ch;
}

/* ---------- FAQ ---------- */
.sp-faq { margin-top: 1.6rem; display: grid; gap: .7rem; }
.sp-faq details {
  background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: 14px;
  padding: 1rem 1.2rem; box-shadow: var(--sp-shadow);
  transition: border-color .2s ease, box-shadow .24s ease;
}
.sp-faq details[open] { border-color: var(--sp-sage); box-shadow: 0 18px 36px -26px rgba(4,20,32,.4); }
.sp-faq summary {
  cursor: pointer; list-style: none; font-size: .92rem; font-weight: 720; color: var(--sp-ink);
  display: flex; align-items: center; justify-content: space-between; gap: 1rem;
}
.sp-faq summary::-webkit-details-marker { display: none; }
.sp-faq summary::after {
  content: "+"; flex: none; width: 22px; height: 22px; border-radius: 7px;
  display: grid; place-items: center; font-size: .9rem; font-weight: 700;
  color: var(--sp-brand); background: var(--sp-brand-soft); border: 1px solid #cfe1de;
  transition: transform .22s ease;
}
.sp-faq details[open] summary::after { content: "–"; transform: rotate(180deg); }
.sp-faq p {
  margin: .7rem 0 0; font-size: .85rem; line-height: 1.68; color: var(--sp-ink-2);
  max-width: 74ch;
}


/* Streamlit promotes headings inside raw HTML into heading widgets; keep them
   looking like the markup was written by hand. */
.sp-lp h1, .sp-lp h2, .sp-lp h3 { padding: 0 !important; }
.sp-lp [data-testid="stHeaderActionElements"] { display: none !important; }
.sp-lp h1 a, .sp-lp h2 a, .sp-lp h3 a { display: none !important; }


/* headings inside the landing container (streamlit wraps h1/h2/h3 in a widget) */
.st-key-lp h1, .st-key-lp h2, .st-key-lp h3 { padding: 0 !important; margin-top: 0 !important; }
.st-key-lp [data-testid="stHeaderActionElements"] { display: none !important; }

@media (prefers-reduced-motion: reduce) {
  .sp-lp-hero, .sp-mock, .sp-reveal, .sp-mock .pick { animation: none !important; }
  .sp-lp-hero::before, .sp-lp-hero::after { animation: none !important; }
}

@media (max-width: 980px) {
  .sp-lp-hero { grid-template-columns: 1fr; padding: 2.2rem 1.6rem 2.4rem; gap: 1.8rem; }
  .sp-strip { grid-template-columns: repeat(2, 1fr); }
  .sp-steps-wrap, .sp-featgrid, .sp-auth-band { grid-template-columns: 1fr; }
  .sp-site-nav { display: none; }
  .sp-site-foot { grid-template-columns: 1fr 1fr; }
  .sp-lp-title { font-size: 1.7rem; }
}
</style>
"""
