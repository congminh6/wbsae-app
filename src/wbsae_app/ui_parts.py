"""Styles, small UI helpers, the front-page illustration and the help texts."""
from __future__ import annotations

from shiny import ui

NAVY, NAVY2, CYAN = "#0b2350", "#123a7a", "#25b5e6"

CSS = f"""
:root{{--navy:{NAVY};--navy2:{NAVY2};--cyan:{CYAN};--ok:#1f7a3a;--okbg:#e6f4ea;--warn:#8a6100;--warnbg:#fff6dc;
  --err:#b3261e;--errbg:#fdecea;--line:#e3e8f0;--muted:#5f6b7a;--bg:#f4f6fa}}
body{{background:var(--bg);font-family:Inter,"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;color:#1c2530}}
.container-fluid{{padding:0}}
.wb-top{{background:linear-gradient(90deg,var(--navy),var(--navy2));color:#fff;padding:.6rem 1.5rem;display:flex;
  align-items:center;justify-content:space-between}}
.wb-brand a{{color:#fff;text-decoration:none;font-weight:600;font-size:1.05rem}}
.wb-brand small{{display:block;color:#b9c7e3;font-size:.75rem;font-weight:400}}
.wb-top .btn{{background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.25);font-size:.8rem}}
.wb-top .dropdown-menu a{{font-size:.85rem}}
.wb-main{{max-width:1240px;margin:0 auto;padding:1rem 1.5rem 3rem}}
.wb-head{{display:flex;justify-content:space-between;align-items:center;margin:.4rem 0 .6rem}}
.wb-head h4{{margin:0;font-weight:600}}
.wb-head .btn{{font-size:.8rem}}
.wb-steps{{display:flex;flex-wrap:wrap;gap:.35rem;margin-bottom:1rem}}
.wb-steps .btn{{border-radius:2rem;font-size:.8rem;padding:.25rem .75rem .25rem .3rem;border:1px solid var(--line);
  background:#fff;color:#1c2530}}
.wb-steps .btn .n{{display:inline-flex;width:1.35rem;height:1.35rem;border-radius:50%;align-items:center;
  justify-content:center;font-size:.72rem;margin-right:.35rem;background:#cfd8e6;color:#fff;font-weight:600}}
.wb-steps .btn.done{{border-color:#b7dfc3}} .wb-steps .btn.done .n{{background:var(--ok)}}
.wb-steps .btn.todo{{border-color:#f0d48a}} .wb-steps .btn.todo .n{{background:#e0a800}}
.wb-steps .btn.current{{background:var(--navy2);color:#fff;border-color:var(--navy2)}}
.wb-steps .btn.current .n{{background:#fff;color:var(--navy2)}}
.wb-card{{background:#fff;border:1px solid var(--line);border-radius:.6rem;padding:1.25rem 1.5rem;
  box-shadow:0 1px 2px rgba(16,24,40,.04)}}
.wb-walkthrough-toggle{{margin:.2rem 0 .5rem;font-size:.85rem}}
.wb-tour-stage{{max-width:22rem;margin:.35rem 0;font-size:.8rem}}
.wb-tour-stage label{{font-weight:600;display:block;margin-bottom:.2rem}}
.wb-walkthrough{{background:#eef4fb;border:1px solid #cfe0f3;border-left:4px solid var(--navy2);
  border-radius:.4rem;padding:.7rem .9rem;margin:.5rem 0 1rem;font-size:.86rem;color:#284a75}}
.wb-walkthrough p{{margin:.25rem 0 0}}
.wb-tour-highlight{{outline:4px solid #e89700!important;outline-offset:4px;scroll-margin:9rem}}
.wb-tour{{position:fixed;z-index:1100;width:min(360px,calc(100vw - 24px));max-height:calc(100vh - 24px);
  overflow:auto;background:#fff;border:2px solid #123a7a;border-radius:.65rem;padding:1rem;
  box-shadow:0 8px 30px rgba(11,35,80,.28);font-size:.88rem}}
.wb-tour-header,.wb-tour-actions{{display:flex;justify-content:space-between;align-items:center;gap:.5rem}}
.wb-tour-header span{{font-weight:600;color:#52637d;font-size:.78rem}}
.wb-tour h2{{font-size:1.05rem;font-weight:700;color:var(--navy);margin:.65rem 0 .35rem}}
.wb-tour p{{margin:.35rem 0 .65rem}} #wb-tour-status{{color:#8a6100;font-size:.8rem}}
.wb-tour-arrow{{position:fixed;z-index:1101;pointer-events:none;width:0;height:0;
  border-left:9px solid transparent;border-right:9px solid transparent}}
.wb-tour-arrow.up{{border-bottom:10px solid var(--navy2)}}
.wb-tour-arrow.down{{border-top:10px solid var(--navy2)}}
.wb-sec{{font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:600;
  margin:.4rem 0 .5rem}}
.wb-note{{border-radius:.4rem;padding:.55rem .85rem;margin:.5rem 0 .9rem;font-size:.88rem;border:1px solid}}
.wb-note.warn{{background:var(--warnbg);border-color:#f0d48a;color:var(--warn)}}
.wb-note.ok{{background:var(--okbg);border-color:#b7dfc3;color:var(--ok)}}
.wb-note.err{{background:var(--errbg);border-color:#f3b8b3;color:var(--err)}}
.wb-note.info{{background:#eef4fb;border-color:#cfe0f3;color:#284a75}}
.wb-note ul{{margin:.2rem 0 0;padding-left:1.1rem}}
.wb-q{{display:inline-flex;width:1rem;height:1rem;border-radius:50%;background:#7c93b8;color:#fff;font-size:.65rem;
  align-items:center;justify-content:center;margin-left:.3rem;cursor:help;vertical-align:middle}}
.wb-req{{color:var(--err);margin-left:.15rem}}
.form-label,.control-label{{font-size:.86rem;font-weight:600}}
.wb-active{{font-size:.78rem;color:var(--ok);margin:.3rem 0 .8rem}} .wb-active.none{{color:var(--muted)}}
.wb-file{{display:flex;gap:.4rem;align-items:flex-end}} .wb-file .form-group{{flex:1;margin-bottom:0}}
.wb-file .btn{{margin-bottom:0}}
.wb-nav{{display:flex;justify-content:space-between;margin-top:1.4rem}}
#run_log{{max-height:14rem;overflow:auto}}
#run_panel.recalculating,#run_gate.recalculating,#run_log.recalculating{{opacity:1!important}}
.wb-editing{{background:#f3f6fb;border:1px solid #d7e0ee;border-radius:8px;padding:.5rem .8rem;margin:.2rem 0 .9rem}}
.wb-subtabs{{margin:.4rem 0 .9rem}} .wb-subtabs .nav-link{{font-size:.85rem;padding:.35rem .8rem;color:var(--muted)}}
.wb-subtabs .nav-link.active{{color:var(--navy2);font-weight:600}}
.wb-layout .btn{{border:1px solid rgba(255,255,255,.45);color:#fff;font-size:.78rem}}
.wb-layout .btn.active{{background:#fff;color:var(--navy2)}}
.wb-scroll{{max-height:28rem;overflow:auto;border:1px solid var(--line);border-radius:.4rem;margin-bottom:.6rem}}
.wb-scroll table{{margin-bottom:0}}
.wb-scroll tr:first-child th{{position:sticky;top:0;z-index:2;background:#fff;box-shadow:inset 0 -1px 0 var(--line)}}
.wb-sum td,.wb-sum th{{font-size:.84rem;padding:.3rem .5rem;border-bottom:1px solid var(--line)}}
.wb-sum th{{width:45%;color:var(--muted);font-weight:500}} .wb-sum .sec td{{font-weight:600;font-size:.75rem;
  text-transform:uppercase;letter-spacing:.05em;color:var(--navy2);padding-top:.8rem}}
.wb-badge{{display:inline-block;font-size:.7rem;font-weight:700;padding:.05rem .45rem;border-radius:.3rem}}
.wb-badge.ERROR{{background:var(--errbg);color:var(--err)}} .wb-badge.WARNING{{background:var(--warnbg);color:var(--warn)}}
.wb-badge.INFO{{background:#eef4fb;color:#284a75}}
.wb-prog{{height:1.2rem;background:#e9eef5;border-radius:.3rem;overflow:hidden;margin:.6rem 0}}
.wb-prog div{{height:100%;background:var(--navy2);color:#fff;font-size:.72rem;text-align:center;line-height:1.2rem}}
.wb-prog div.run{{background-image:linear-gradient(45deg,rgba(255,255,255,.18) 25%,transparent 25%,transparent 50%,
  rgba(255,255,255,.18) 50%,rgba(255,255,255,.18) 75%,transparent 75%);background-size:1rem 1rem;
  animation:wbstripe 1s linear infinite}}
@keyframes wbstripe{{from{{background-position:1rem 0}}to{{background-position:0 0}}}}
.wb-stages span{{margin-right:1rem;font-size:.85rem;color:var(--muted)}} .wb-stages .d{{color:var(--ok)}}
.wb-stages .c{{color:var(--navy2);font-weight:600}}
.wb-kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:.8rem;margin:.4rem 0 1rem}}
.wb-kpi{{background:#fff;border:1px solid var(--line);border-radius:.6rem;padding:.9rem 1rem}}
.wb-kpi .v{{font-size:1.9rem;font-weight:700;color:var(--navy)}} .wb-kpi .l{{font-size:.8rem;color:var(--muted)}}
pre.log{{max-height:20rem;overflow:auto;font-size:.78rem}}
.wb-load{{margin-top:1rem}}
"""

# Glass look (top bar, icons, landing page). Plain string: no f-string brace doubling.
GLASS_CSS = """
html{scroll-padding-top:5.5rem;scroll-padding-bottom:6.5rem}
#shiny-notification-panel{bottom:6.2rem!important}
@font-face{font-family:Inter;font-style:normal;font-weight:100 900;font-display:swap;
  src:url("fonts/InterVariable.woff2") format("woff2")}
body{font-size:.9375rem;letter-spacing:-.006em;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}
h1,h2,h3,h4,h5,h6{letter-spacing:-.015em}
.wb-kcard .v,.wb-tbl td,.wb-kpi .v,table{font-variant-numeric:tabular-nums}
:root{--ink:#18212d;--glass:rgba(255,255,255,.58);--glass-line:rgba(255,255,255,.75);
  --glass-shadow:0 12px 32px rgba(70,50,30,.10);--blue:#1f5eff}
body{background:
  radial-gradient(1100px 620px at 8% -8%,#fbe1cc 0,rgba(251,225,204,0) 62%),
  radial-gradient(900px 640px at 98% 4%,#e2dbf6 0,rgba(226,219,246,0) 58%),
  radial-gradient(900px 600px at 55% 112%,#f7e3d2 0,rgba(247,227,210,0) 62%),#f5f0ea;
  background-attachment:fixed}
.wb-top{position:sticky;top:0;z-index:1000;background:rgba(255,255,255,.62);color:var(--ink);
  -webkit-backdrop-filter:blur(16px) saturate(150%);backdrop-filter:blur(16px) saturate(150%);
  border-bottom:1px solid rgba(255,255,255,.75);box-shadow:0 1px 0 rgba(20,30,50,.05);padding:.55rem 1.5rem}
.wb-top .wb-brandrow{display:flex;align-items:center;gap:.7rem}
.wb-brand a{color:var(--ink);font-weight:700}
.wb-brand small{color:#5b6573}
.wb-top .btn{background:transparent;color:#2a3442;border:1px solid transparent;font-size:.85rem;border-radius:.6rem}
.wb-top .btn:hover,.wb-top .btn.show{background:rgba(255,255,255,.75);border-color:rgba(20,30,50,.08)}
.wb-top .dropdown-menu{background:rgba(255,255,255,.88);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);
  border:1px solid var(--glass-line);border-radius:.8rem;box-shadow:var(--glass-shadow);padding:.35rem}
.wb-top .dropdown-item{border-radius:.5rem}
.wb-layout .btn{border:1px solid rgba(20,30,50,.12);color:#2a3442;background:rgba(255,255,255,.55)}
.wb-layout .btn.active{background:var(--blue);border-color:var(--blue);color:#fff}
body.wb-on-start .wb-layout:not(.wb-dockmode){display:none}
.wb-ico{flex:none;width:2.5rem;height:2.5rem;border-radius:.8rem;display:inline-flex;align-items:center;
  justify-content:center;box-shadow:inset 0 1px 0 rgba(255,255,255,.5),0 4px 10px rgba(30,30,60,.14)}
.wb-ico svg{width:1.25rem;height:1.25rem;fill:none;stroke:#fff;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.wb-ico.sm{width:2.1rem;height:2.1rem;border-radius:.65rem} .wb-ico.sm svg{width:1.1rem;height:1.1rem}
.wb-ico.c-blue{background:linear-gradient(160deg,#61a4ff,#2463eb)}
.wb-ico.c-teal{background:linear-gradient(160deg,#3fd6c1,#0f9488)}
.wb-ico.c-purple{background:linear-gradient(160deg,#a98bff,#6d3fe0)}
.wb-ico.c-pink{background:linear-gradient(160deg,#ff8fb8,#e0457f)}
.wb-ico.c-amber{background:linear-gradient(160deg,#ffd15c,#f29a0b)}
.wb-ico.c-orange{background:linear-gradient(160deg,#ffa36b,#f0621f)}
.wb-ico.c-green{background:linear-gradient(160deg,#5fdc8a,#16a34a)}
.wb-ico.c-dark{background:linear-gradient(160deg,#3b4658,#141b26)}
/* dock: the step buttons as glossy tiles */
.wb-dock{position:fixed;left:1.25rem;top:5.6rem;z-index:950;display:flex;flex-direction:column;align-items:center;
  gap:.75rem;padding:.85rem .65rem;border-radius:2.4rem;background:rgba(255,255,255,.42);
  -webkit-backdrop-filter:blur(18px) saturate(150%);backdrop-filter:blur(18px) saturate(150%);
  border:1px solid rgba(255,255,255,.85);box-shadow:0 14px 36px rgba(70,50,30,.12)}
.wb-dock .wb-steps{display:flex;flex-direction:column;gap:.75rem;margin:0;flex-wrap:nowrap}
.wb-dock .wb-steps .btn,.wb-dock .wb-dock-btn{position:relative;width:3.2rem;height:3.2rem;padding:0;border:none;
  border-radius:1rem;background:transparent;color:inherit;box-shadow:none}
.wb-dock .wb-ico{width:3.2rem;height:3.2rem;border-radius:1rem;transition:transform .12s,opacity .12s,box-shadow .12s;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.55),inset 0 -2px 4px rgba(0,0,0,.08),0 6px 14px rgba(30,30,60,.16)}
.wb-dock .wb-ico svg{width:1.45rem;height:1.45rem}
.wb-dock .btn:hover .wb-ico{transform:translateY(-1px) scale(1.04)}
.wb-dock .wb-steps .btn:not(.current):not(.done) .wb-ico{opacity:.62}
.wb-dock .wb-steps .btn.current .wb-ico{opacity:1;box-shadow:0 0 0 3px #fff,0 0 0 5px #2463eb,0 8px 18px rgba(36,99,235,.3)}
.wb-dock .wb-steps .btn.current::before{content:"";position:absolute;left:-.95rem;top:50%;width:.38rem;height:.38rem;
  border-radius:50%;background:var(--ink);transform:translateY(-50%)}
.wb-dock .wb-steps .btn .n{position:absolute;top:-.32rem;right:-.32rem;display:flex;width:1.2rem;height:1.2rem;
  border-radius:50%;align-items:center;justify-content:center;font-size:.62rem;font-weight:700;margin:0;
  background:#fff;color:#5b6573;border:1px solid rgba(20,30,50,.12);box-shadow:0 2px 5px rgba(0,0,0,.12)}
.wb-dock .wb-steps .btn.done .n{background:#16a34a;color:#fff;border-color:#16a34a}
.wb-dock .wb-steps .btn.todo .n{background:#f59e0b;color:#fff;border-color:#f59e0b}
.wb-dock .wb-steps .btn.current .n{background:#2463eb;color:#fff;border-color:#2463eb}
body.wb-on-start .wb-dock .wb-steps .btn .n{background:#fff;color:#5b6573;border-color:rgba(20,30,50,.12)}
body.wb-on-start .wb-dock .wb-steps .btn .wb-ico{opacity:1}
.wb-dock .lbl{position:absolute;left:calc(100% + .9rem);top:50%;transform:translate(-4px,-50%);white-space:nowrap;
  background:rgba(255,255,255,.94);color:var(--ink);border:1px solid rgba(20,30,50,.08);border-radius:.6rem;
  padding:.35rem .7rem;font-size:.8rem;font-weight:600;box-shadow:0 6px 16px rgba(0,0,0,.1);opacity:0;
  pointer-events:none;transition:opacity .12s,transform .12s}
.wb-dock .btn:hover .lbl,.wb-dock .btn:focus-visible .lbl{opacity:1;transform:translate(0,-50%)}
.wb-dock-sep{width:2rem;height:1px;background:rgba(20,30,50,.1)}
.wb-ico.c-plain{background:linear-gradient(180deg,#fff,#f1f2f5)} .wb-ico.c-plain svg{stroke:#18212d}
.wb-ver{font-size:.74rem;font-weight:700;color:var(--ink)}
.wb-main{max-width:2600px!important;padding-left:7.4rem!important;padding-right:clamp(1.5rem,3vw,4rem)!important}
.wb-ico.xs{width:1.7rem;height:1.7rem;border-radius:.5rem} .wb-ico.xs svg{width:.95rem;height:.95rem}
/* page header and dashboard cards */
.wb-landing{display:flex;flex-direction:column;gap:1.1rem;padding-top:.8rem}
.wb-eyebrow{font-size:.72rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--blue)}
.wb-pagehead{display:flex;justify-content:space-between;align-items:flex-end;gap:1rem;flex-wrap:wrap}
.wb-pagehead h1{font-size:2rem;font-weight:700;color:var(--ink);margin:.3rem 0 .35rem;letter-spacing:-.025em}
.wb-sub{color:#5b6573;margin:0;max-width:46rem}
.btn.wb-btn-primary{background:linear-gradient(180deg,#3b74ff,#1f55e6);color:#fff;border:none;border-radius:.85rem;
  padding:.65rem 1.2rem;font-weight:600;box-shadow:0 8px 18px rgba(31,85,230,.28)}
.btn.wb-btn-glass{background:rgba(255,255,255,.8);border:1px solid rgba(20,30,50,.12);color:var(--ink);
  border-radius:.75rem;font-weight:500}
.wb-glass{background:var(--glass);-webkit-backdrop-filter:blur(18px) saturate(140%);backdrop-filter:blur(18px) saturate(140%);
  border:1px solid var(--glass-line);border-radius:1.1rem;box-shadow:var(--glass-shadow)}
.wb-kgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:1rem}
.wb-kcard{padding:1rem 1.1rem}
.wb-kcard .l{font-size:.8rem;color:#5b6573}
.wb-kcard .v{font-size:2rem;font-weight:700;color:var(--ink);line-height:1.15;margin:.15rem 0;letter-spacing:-.02em}
.wb-kcard .s{font-size:.74rem;color:#6b7482}
.wb-card2{background:#fff;border:1px solid rgba(20,30,50,.06);border-radius:1.1rem;padding:1.15rem 1.3rem;
  box-shadow:0 8px 24px rgba(70,50,30,.07);display:flex;flex-direction:column;min-width:0}
.wb-ct{display:flex;justify-content:space-between;align-items:baseline;gap:.6rem;margin-bottom:.9rem}
.wb-ct b{font-size:1.02rem;color:var(--ink)} .wb-ct span{font-size:.75rem;color:#6b7482}
.wb-foot{font-size:.75rem;color:#6b7482;margin:.7rem 0 0}
.wb-grid-a{display:grid;grid-template-columns:5fr 7fr;gap:1rem;align-items:stretch}
.wb-grid-b{display:grid;grid-template-columns:1fr 1fr;gap:1rem;align-items:stretch}
.wb-grid-b>.wb-card2:last-child{grid-column:1/-1}
.wb-grid-even{display:grid;grid-template-columns:1fr 1fr;gap:1.2rem;align-items:end}
.wb-tilemap{flex:1;display:grid;grid-template-columns:repeat(4,1fr);grid-auto-rows:minmax(3.6rem,1fr);gap:.4rem}
.wb-tilemap div{border-radius:.45rem;display:flex;align-items:flex-end;padding:.35rem .45rem;
  font-size:.7rem;font-weight:700;color:#2b2118}
.wb-legend{display:flex;align-items:center;gap:.6rem;margin-top:.75rem;font-size:.74rem;color:#6b7482}
.wb-legend i{flex:1;height:.4rem;border-radius:1rem;background:linear-gradient(90deg,#fde7d6,#e8704f)}
.wb-tbl{width:100%;border:1px solid rgba(20,30,50,.08);border-radius:.8rem;border-collapse:separate;border-spacing:0;
  overflow:hidden;font-size:.84rem}
.wb-tbl th{font-size:.74rem;font-weight:600;color:#5b6573;padding:.55rem .8rem;border-bottom:1px solid rgba(20,30,50,.08)}
.wb-tbl td{padding:.5rem .8rem;border-bottom:1px solid rgba(20,30,50,.06);color:#3a4452}
.wb-tbl tr:last-child td{border-bottom:none}
.wb-stepcell{display:flex;align-items:center;gap:.6rem;font-weight:600;color:var(--ink);white-space:nowrap}
.wb-dots{list-style:none;padding:0;margin:0 0 .9rem}
.wb-dots li{position:relative;padding-left:1.1rem;margin:.3rem 0;font-size:.88rem;color:#3a4452}
.wb-dots li::before{content:"";position:absolute;left:0;top:.5rem;width:.5rem;height:.5rem;border-radius:50%;background:#16a34a}
.wb-dots li+li::before{background:#c4c9d1}
.wb-tiles3{flex:1;display:grid;grid-template-columns:repeat(3,1fr);gap:.6rem}
.wb-tiles3>.btn.wb-tile{height:100%}
.btn.wb-tile{position:relative;display:flex;flex-direction:column;justify-content:flex-start;align-items:stretch;
  text-align:left;padding:.85rem .9rem 1.9rem;border:1px solid rgba(20,30,50,.1);border-radius:.85rem;background:#fff;
  white-space:normal}
.btn.wb-tile .action-label{display:flex;flex-direction:column;align-items:flex-start;gap:.35rem}
.btn.wb-tile b{font-size:.9rem;color:var(--ink)} .btn.wb-tile span:not(.go):not(.wb-ico){font-size:.74rem;color:#6b7482;line-height:1.3}
.btn.wb-tile .go{position:absolute;right:.8rem;bottom:.55rem;font-size:1rem;color:#18212d}
.wb-loadrow{display:grid;grid-template-columns:minmax(0,1fr) 13rem;gap:.5rem;align-items:end;margin-bottom:.2rem}
.wb-loadrow .form-group{margin-bottom:0;width:100%!important;min-width:0}
.wb-loadrow .form-control,.wb-loadrow .selectize-input{height:2.5rem;min-height:2.5rem}
.wb-loadrow .selectize-input{display:flex;align-items:center;padding-top:0;padding-bottom:0}
.wb-btns{display:flex;gap:.5rem;min-width:0}
.wb-card2 .wb-btns .btn.wb-btn-glass{flex:1;min-width:0;justify-content:center;padding:0 .6rem;margin:0;align-self:auto}
.wb-card2 .btn.wb-btn-glass{height:2.5rem;padding:0 1.1rem;display:inline-flex;align-items:center;align-self:flex-start}
.wb-card2 .selectize-input{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* step pages: header, part cards, pill tabs, bottom bar */
.wb-head{justify-content:flex-end!important;margin:.2rem 0 -2.4rem!important;position:relative;z-index:3;pointer-events:none}
.wb-head>div{pointer-events:auto}
.wb-head .btn.wb-btn-glass{height:2.2rem;display:inline-flex;align-items:center;font-size:.82rem;padding:0 .9rem}
.wb-card.wb-step{background:transparent;border:none;box-shadow:none;padding:0;border-radius:0}
.wb-step>.wb-stephead{margin:.6rem 0 1rem;padding-right:15rem}
.wb-step>.wb-stephead h1{font-size:1.85rem;font-weight:700;color:var(--ink);margin:.3rem 0 .3rem;letter-spacing:-.025em}
.wb-step>.wb-part{min-width:0}
.wb-step>.wb-part{background:#fff;border:1px solid rgba(20,30,50,.06);border-radius:1.1rem;padding:1.25rem 1.4rem;
  box-shadow:0 8px 24px rgba(70,50,30,.07);margin-bottom:1rem}
.wb-step>.wb-part-long::before{content:attr(data-title);display:block;font-size:1.05rem;font-weight:700;color:var(--ink);
  margin-bottom:.9rem;letter-spacing:-.01em}
.wb-step>.wb-subtabs{display:flex;flex-wrap:wrap;gap:.25rem;width:fit-content;max-width:100%;margin:0 0 1rem;padding:.3rem;
  border:1px solid var(--glass-line);border-radius:999px;background:rgba(255,255,255,.55);
  -webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 4px 14px rgba(70,50,30,.06)}
.wb-step>.wb-subtabs[style*="display: none"]{display:none!important}
.wb-step>.wb-subtabs .nav-link{border:none!important;border-radius:999px;color:#4a5563;font-weight:500;font-size:.86rem;
  padding:.42rem 1rem;background:transparent}
.wb-step>.wb-subtabs .nav-link:hover{color:var(--ink);background:rgba(255,255,255,.6)}
.wb-step>.wb-subtabs .nav-link.active{background:#fff;color:var(--ink);font-weight:600;box-shadow:0 2px 8px rgba(20,30,50,.1)}
.wb-step>.wb-nav{position:sticky;bottom:.8rem;z-index:20;margin-top:1rem;padding:.7rem .8rem;border-radius:1.1rem;
  background:rgba(255,255,255,.72);-webkit-backdrop-filter:blur(16px) saturate(150%);backdrop-filter:blur(16px) saturate(150%);
  border:1px solid var(--glass-line);box-shadow:0 10px 30px rgba(70,50,30,.14)}
.wb-nav .btn{height:2.6rem;display:inline-flex;align-items:center;padding:0 1.2rem;border-radius:.85rem;font-weight:600}
/* inputs, buttons, notes, chips, tables */
/* controls: one height system so inputs and buttons line up */
:root{--ctl:2.5rem;--ctl-sm:2.5rem}
.wb-main .form-control:not(textarea),.wb-main .form-select,.wb-main .selectize-input{min-height:var(--ctl)}
.wb-main .form-control,.wb-main .form-select,.wb-main .selectize-input{border-radius:.65rem;border-color:rgba(20,30,50,.16)}
.wb-main .selectize-input{display:flex;align-items:center;flex-wrap:wrap;padding-top:.3rem;padding-bottom:.3rem}
.wb-main .form-control:focus,.wb-main .form-select:focus,.wb-main .selectize-input.focus{border-color:#5b8cff;
  box-shadow:0 0 0 3px rgba(36,99,235,.15)}
.wb-main .btn:not(.wb-tile),.wb-landing .btn:not(.wb-tile){border-radius:.7rem;min-height:var(--ctl);display:inline-flex;align-items:center;
  justify-content:center;gap:.35rem;padding-top:0;padding-bottom:0;line-height:1.2}
.wb-main .btn.btn-sm,.wb-landing .btn.btn-sm{min-height:var(--ctl-sm)}
.wb-main .btn.wb-tile,.wb-main .nav-link{min-height:0}
.wb-file{align-items:flex-end} .wb-file .btn{min-height:var(--ctl);flex:none}
/* inputs that share a row with buttons (inline flex rows) line up on one baseline */
.wb-step [style*="display:flex"]>.form-group,.wb-step [style*="display:flex"]>.shiny-input-container{margin-bottom:0}
details.wb-code-panel .btn{min-height:2.1rem!important}
.wb-main .checkbox bslib-tooltip,.wb-main .radio bslib-tooltip,.wb-main .form-check bslib-tooltip{display:inline}
.wb-main .shiny-input-container:has(>.checkbox),.wb-main .shiny-input-container:has(>.shiny-options-group){width:auto;max-width:100%}
/* a section whose own heading repeats its title shows that heading as the card title */
.wb-step>.wb-part-long.wb-part-titled::before{display:none}
.wb-step .wb-dup-title{font-size:1.05rem!important;font-weight:700;color:var(--ink);letter-spacing:-.01em}
/* plain buttons: white, light grey on hover */
.wb-main .btn-default:not(.btn-primary):not(.wb-btn-primary):not(.btn-success):not(.wb-btn-glass):not(.wb-tile){
  background:#fff;border:1px solid rgba(20,30,50,.15);color:var(--ink);font-weight:500}
.wb-main .btn-default:not(.btn-primary):not(.wb-btn-primary):not(.btn-success):not(.wb-btn-glass):not(.wb-tile):hover{
  background:#f3f5f8;color:var(--ink)}
/* blue primary buttons keep their colour on hover, focus and press */
.btn.btn-primary,.btn.wb-btn-primary{background:linear-gradient(180deg,#3b74ff,#1f55e6)!important;border:none!important;
  color:#fff!important;font-weight:600;box-shadow:0 6px 14px rgba(31,85,230,.24)}
.btn.btn-primary:hover,.btn.wb-btn-primary:hover,.btn.btn-primary:focus-visible,.btn.wb-btn-primary:focus-visible{
  background:linear-gradient(180deg,#4a80ff,#2a5ff0)!important;color:#fff!important;box-shadow:0 8px 18px rgba(31,85,230,.32)}
.btn.btn-primary:active,.btn.wb-btn-primary:active{background:linear-gradient(180deg,#2f66f0,#1a4bd0)!important;color:#fff!important}
/* green run button */
.btn.btn-success{background:linear-gradient(180deg,#34c46a,#16a34a)!important;border:none!important;color:#fff!important;
  font-weight:600;box-shadow:0 6px 14px rgba(22,163,74,.24)}
.btn.btn-success:hover,.btn.btn-success:focus-visible{background:linear-gradient(180deg,#3fd077,#1aae51)!important;color:#fff!important}
/* glass and outline buttons */
.btn.wb-btn-glass{background:rgba(255,255,255,.85)!important;border:1px solid rgba(20,30,50,.12)!important;color:var(--ink)!important}
.btn.wb-btn-glass:hover{background:#fff!important;border-color:rgba(36,99,235,.35)!important;color:var(--ink)!important}
.wb-main .btn-outline-primary{background:#fff;border:1px solid rgba(36,99,235,.45);color:#1f55e6}
.wb-main .btn-outline-primary:hover{background:#eef3ff;border-color:#1f55e6;color:#1f55e6}
.wb-main .btn-outline-danger{background:#fff;border:1px solid rgba(220,38,38,.45);color:#c81e1e}
.wb-main .btn-outline-danger:hover{background:#fdecec;color:#b91c1c}
.btn.wb-tile:hover{background:#fff!important;border-color:#2463eb!important}
.btn:disabled,.btn.disabled{opacity:.55}
.wb-note{border-radius:.85rem;border-color:transparent!important}
.wb-badge{border-radius:999px;padding:.12rem .6rem;font-weight:600}
.wb-sec{color:#6b7482;letter-spacing:.05em}
/* one card per section, as in the mockups: cards inside a part are flattened and separated by a rule */
.wb-step .wb-part .wb-card{background:transparent;border:none;border-radius:0;box-shadow:none;padding:0!important;margin:0}
.wb-step .wb-part .wb-card~.wb-card{border-top:1px solid rgba(20,30,50,.08);padding-top:1rem!important;margin-top:1rem!important}
.wb-card:not(.wb-step){border-radius:1.1rem;border-color:rgba(20,30,50,.07);box-shadow:0 8px 24px rgba(70,50,30,.07)}
.wb-main .table{font-size:.86rem;--bs-table-bg:transparent}
.wb-main .table>thead>tr>th,.wb-main .table>tbody>tr>th{color:#5b6573;font-weight:600;font-size:.78rem;
  border-bottom:1px solid rgba(20,30,50,.1)}
.wb-main .table td{border-color:rgba(20,30,50,.06);vertical-align:middle}
.wb-scroll{border-color:rgba(20,30,50,.08);border-radius:.85rem}
.wb-prog{border-radius:999px;height:.9rem} .wb-prog div{background:linear-gradient(90deg,#3b74ff,#1f55e6);line-height:.9rem;font-size:.66rem}
.wb-kpis{gap:1rem}
.wb-kpi{background:var(--glass);-webkit-backdrop-filter:blur(18px) saturate(140%);backdrop-filter:blur(18px) saturate(140%);
  border:1px solid var(--glass-line);border-radius:1.1rem;box-shadow:var(--glass-shadow);padding:1rem 1.1rem}
.wb-kpi .v{font-weight:700;color:var(--ink);letter-spacing:-.02em}
.wb-kpi .l{color:#5b6573}
/* code panels: dark cards like the mockup */
details.wb-code-panel{background:#141b26;color:#d7dce4;border-radius:1rem;padding:.8rem 1.1rem;margin:1rem 0!important;
  box-shadow:0 10px 26px rgba(15,20,30,.25)}
details.wb-code-panel>summary{color:#fff;font-weight:600;font-size:.8rem;letter-spacing:.04em;margin:0}
details.wb-code-panel[open]>summary{margin-bottom:.6rem}
details.wb-code-panel .text-muted,details.wb-code-panel p{color:#9aa3b2!important}
details.wb-code-panel .nav-tabs{border:none;gap:.3rem;margin:.2rem 0 .3rem}
details.wb-code-panel .nav-tabs .nav-link{border:none;border-radius:.55rem;color:#9aa3b2;padding:.3rem .8rem;font-size:.8rem;
  background:transparent}
details.wb-code-panel .nav-tabs .nav-link.active{background:rgba(255,255,255,.12);color:#fff}
details.wb-code-panel pre,details.wb-code-panel pre code{background:transparent!important;color:#e6e9ef;border:none;font-size:.8rem}
details.wb-code-panel pre{background:rgba(255,255,255,.04)!important;border-radius:.6rem;padding:.8rem;max-height:26rem}
details.wb-code-panel .btn{background:transparent;border:1px solid rgba(255,255,255,.28);color:#fff;box-shadow:none}
details.wb-code-panel .btn:hover{background:rgba(255,255,255,.1);color:#fff}
details.wb-code-panel .wb-note{background:rgba(255,255,255,.06);color:#d7dce4}
/* results: dashboard grid in the long layout (model tables side by side, survey vs model next to the map) */
.wb-step-results{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));column-gap:1rem}
.wb-step-results>*{grid-column:1/-1;min-width:0}
@media (min-width:1200px){
  .wb-step-results>.wb-part-long:is([data-title="OLS model"],[data-title="GLS model"],[data-title="Alpha model"]){grid-column:span 2}
  .wb-step-results>.wb-part-long[data-title="Survey vs model"],.wb-step-results>.wb-part-long[data-title="Map"]{grid-column:span 3}
  .wb-step-results>.wb-part-long[data-title="Map"]{order:1}
  .wb-step-results>.wb-part-long[data-title="Map"]~.wb-part-long:not([data-title="Map"]),
  .wb-step-results>.wb-part-long[data-title="Chart"]{order:2}
  .wb-step-results>.wb-nav{order:3}}
/* step menu at the top: the same dock as a horizontal bar under the header */
body.wb-dock-top .wb-dock{position:fixed;top:4.4rem;left:50%;transform:translateX(-50%);flex-direction:row;width:max-content;
  max-width:calc(100% - 2rem);margin:0;padding:.45rem .6rem;border-radius:1.5rem;gap:.4rem}
body.wb-dock-top .wb-dock .wb-steps{flex-direction:row;gap:.25rem}
body.wb-dock-top .wb-dock .wb-steps .btn{width:auto;height:auto;display:flex;align-items:center;
  padding:.3rem .8rem .3rem .3rem;border-radius:1.1rem}
body.wb-dock-top .wb-dock .wb-steps .btn .action-label{position:relative;display:flex;align-items:center;gap:.6rem}
body.wb-dock-top .wb-dock .wb-steps .btn:hover{background:rgba(255,255,255,.7)}
body.wb-dock-top .wb-dock .wb-steps .btn.current{background:#fff;box-shadow:0 3px 10px rgba(20,30,50,.1)}
body.wb-dock-top .wb-dock .wb-steps .btn.current::before{display:none}
body.wb-dock-top .wb-dock .wb-ico{width:2.3rem;height:2.3rem;border-radius:.75rem}
body.wb-dock-top .wb-dock .wb-ico svg{width:1.1rem;height:1.1rem}
body.wb-dock-top .wb-dock .wb-steps .btn.current .wb-ico{box-shadow:0 0 0 2px #fff,0 0 0 4px #2463eb}
body.wb-dock-top .wb-dock .wb-steps .btn .n{top:-.35rem;right:auto;left:1.6rem;width:1.05rem;height:1.05rem;font-size:.58rem}
body.wb-dock-top .wb-dock .wb-steps .lbl{position:static;opacity:1;transform:none;background:none;border:none;box-shadow:none;
  padding:0;font-size:.82rem;font-weight:600;color:var(--ink);pointer-events:auto}
body.wb-dock-top .wb-dock-sep{width:1px;height:2rem}
body.wb-dock-top .wb-dock .wb-dock-btn{width:2.3rem;height:2.3rem}
body.wb-dock-top .wb-dock .wb-dock-btn .lbl{left:50%;top:calc(100% + .6rem);transform:translate(-50%,-4px)}
body.wb-dock-top .wb-dock .wb-dock-btn:hover .lbl{transform:translate(-50%,0)}
body.wb-dock-top .wb-main{padding-left:clamp(1.5rem,3vw,4rem)!important;padding-top:5.4rem!important}
html:has(body.wb-dock-top){scroll-padding-top:9.5rem}
@media (max-width:1350px){
  body.wb-dock-top .wb-dock .wb-steps .btn:not(.current) .lbl{position:absolute;left:50%;top:calc(100% + .6rem);
    transform:translate(-50%,-4px);opacity:0;background:rgba(255,255,255,.94);border:1px solid rgba(20,30,50,.08);
    border-radius:.6rem;padding:.35rem .7rem;box-shadow:0 6px 16px rgba(0,0,0,.1);pointer-events:none}
  body.wb-dock-top .wb-dock .wb-steps .btn:not(.current):hover .lbl{opacity:1;transform:translate(-50%,0)}
  body.wb-dock-top .wb-dock .wb-steps .btn:not(.current){padding-right:.3rem}}
@media (min-width:1700px){.wb-grid-b{grid-template-columns:1fr 1.2fr 1.1fr}
  .wb-grid-b>.wb-card2:last-child{grid-column:auto}
  .wb-grid-b .wb-grid-even{grid-template-columns:1fr;gap:.9rem}
  .wb-grid-a{grid-template-columns:4fr 7fr}
  .wb-pagehead h1{font-size:2.3rem} .wb-kcard .v{font-size:2.3rem}}
@media (max-width:900px){.wb-kgrid{grid-template-columns:repeat(2,1fr)}.wb-grid-a,.wb-grid-b,.wb-grid-even{grid-template-columns:1fr}}
@media (max-width:700px){.wb-dock{display:none}.wb-main{padding-left:1rem!important}.wb-tiles3{grid-template-columns:1fr}}
"""
CSS = CSS + GLASS_CSS

# Line icons (24x24, drawn with stroke="currentColor"-style white strokes via .wb-ico svg).
ICONS = {
    "data": '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v6c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8v-6"/>'
            '<path d="M4.5 11.5v6c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8v-6"/>',
    "vars": '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/>'
            '<circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
    "model": '<path d="M12 3 3 8l9 5 9-5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "sim": '<path d="M18.5 5.5 5.5 18.5"/><circle cx="7.5" cy="7.5" r="2.5"/><circle cx="16.5" cy="16.5" r="2.5"/>',
    "review": '<path d="M10 6h10M10 12h10M10 18h10"/><path d="m3.5 6 1.5 1.5L8 4.5M3.5 12l1.5 1.5L8 10.5M3.5 18l1.5 1.5L8 16.5"/>',
    "run": '<path d="M8 5v14l11-7z"/>',
    "results": '<path d="M4 20h16"/><path d="M7 16v-5M12 16V6M17 16v-8"/>',
    "code": '<path d="m8.5 8-4 4 4 4M15.5 8l4 4-4 4"/>',
    "report": '<path d="M14 3H6.5v18h11V6.5z"/><path d="M14 3v3.5h3.5M9.5 12.5h5M9.5 16h5"/>',
    "check": '<path d="M12 3 5 6v5.5c0 4.2 3 7.8 7 9.5 4-1.7 7-5.3 7-9.5V6z"/><path d="m9 12 2 2 4-4"/>',
    "compass": '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    "folder": '<path d="M3.5 7.5a2 2 0 0 1 2-2h4l2 2h7a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    "grid": '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/>'
            '<rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
}
STEP_LOOK = {"data": ("data", "c-blue"), "vars": ("vars", "c-teal"), "model": ("model", "c-purple"),
             "sim": ("sim", "c-pink"), "review": ("review", "c-amber"), "run": ("run", "c-orange"),
             "results": ("results", "c-green")}


def icon(name: str, color: str, size: str = "") -> ui.Tag:
    return ui.span(ui.HTML(f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'),
                   class_=f"wb-ico {color} {size}".strip())


JS = """
// The start page has its own look; the class follows the wizard step.
(function () {
  document.addEventListener('DOMContentLoaded', function () { document.body.classList.add('wb-on-start'); });
  $(document).on('shiny:inputchanged', function (e) {
    if (e.name === 'wizard') document.body.classList.toggle('wb-on-start', e.value === 'start');
  });
})();
// Step menu at the side (vertical dock) or at the top (horizontal bar), remembered in this browser.
(function () {
  function mode() { try { return localStorage.getItem('wbDock') || 'side'; } catch (e) { return 'side'; } }
  function apply() {
    const m = mode();
    document.body.classList.toggle('wb-dock-top', m === 'top');
    document.querySelectorAll('[data-dock]').forEach(function (b) { b.classList.toggle('active', b.dataset.dock === m); });
  }
  window.wbSetDock = function (m) { try { localStorage.setItem('wbDock', m); } catch (e) {} apply(); };
  document.addEventListener('DOMContentLoaded', apply);
})();
function wbCopy(id, btn) {
  const el = document.getElementById(id);
  if (!el) return;
  const text = el.innerText;
  const done = () => { const t = btn.textContent; btn.textContent = 'Copied'; setTimeout(() => btn.textContent = t, 1500); };
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(done);
  } else {                                   // http on another host: the older way
    const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta);
    ta.select(); document.execCommand('copy'); document.body.removeChild(ta); done();
  }
}
// ---- layout: each step as one long page, or its parts as sub-tabs (remembered in this browser) ----
(function () {
  function layout() { try { return localStorage.getItem('wbLayout') || 'long'; } catch (e) { return 'long'; } }
  function build() {
    document.querySelectorAll('.wb-part-mark').forEach(function (m) {
      const part = document.createElement('div');
      part.className = 'wb-part'; part.dataset.title = m.dataset.part;
      m.parentNode.insertBefore(part, m);
      let n = m.nextElementSibling;
      while (n && !n.classList.contains('wb-part-mark') && !n.classList.contains('wb-nav')) {
        const next = n.nextElementSibling; part.appendChild(n); n = next;
      }
      m.remove();
      const own = Array.from(part.querySelectorAll('b, h4, h5, h6')).find(function (h) {
        return h.textContent.trim() === part.dataset.title && !h.closest('.wb-walkthrough');
      });
      if (own) { part.classList.add('wb-part-titled'); own.classList.add('wb-dup-title'); }
    });
    document.querySelectorAll('.wb-card').forEach(function (card) {
      const parts = Array.from(card.children).filter(function (e) { return e.classList.contains('wb-part'); });
      if (parts.length < 2) return;
      const bar = document.createElement('ul');
      bar.className = 'nav nav-tabs wb-subtabs';
      parts.forEach(function (p, i) {
        const li = document.createElement('li'); li.className = 'nav-item';
        const b = document.createElement('button'); b.type = 'button'; b.className = 'nav-link';
        b.textContent = p.dataset.title;
        b.onclick = function () { card.wbActive = i; apply(); };
        li.appendChild(b); bar.appendChild(li);
      });
      card.insertBefore(bar, parts[0]);
      card.wbActive = 0;
    });
    apply();
  }
  function apply() {
    const mode = layout();
    document.querySelectorAll('.wb-layout [data-layout]').forEach(function (b) {
      b.classList.toggle('active', b.dataset.layout === mode);
    });
    document.querySelectorAll('.wb-subtabs').forEach(function (bar) {
      const card = bar.parentNode;
      const parts = Array.from(card.children).filter(function (e) { return e.classList.contains('wb-part'); });
      const links = bar.querySelectorAll('.nav-link');
      if (card.wbActive >= parts.length) card.wbActive = 0;
      bar.style.display = mode === 'tabs' ? '' : 'none';
      parts.forEach(function (p, i) {
        const on = mode !== 'tabs' || i === card.wbActive;
        const was = p.style.display !== 'none';
        p.style.display = on ? '' : 'none';
        p.classList.toggle('wb-part-long', mode !== 'tabs');
        links[i].parentNode.style.display = '';
        links[i].classList.toggle('active', i === card.wbActive);
        if (on !== was) {            // let Shiny draw outputs that just became visible
          $(p).trigger(on ? 'shown' : 'hidden');
          if (on) window.dispatchEvent(new Event('resize'));
        }
      });
      const next = card.querySelector('[id^="next_"]');
      const back = card.querySelector('[id^="back_"]');
      const stepNames = {
        data: 'Input data', vars: 'Map variables', model: 'Model',
        sim: 'Indicators & simulation', review: 'Review & check',
        run: 'Run', results: 'Results'
      };
      const ids = ['data', 'vars', 'model', 'sim', 'review', 'run', 'results'];
      if (mode === 'tabs' && parts.length > 1) {
        const i = card.wbActive;
        if (next) {
          if (i < parts.length - 1) next.textContent = 'Next: ' + parts[i + 1].dataset.title;
          else {
            const stepId = next.id.replace('next_', '');
            const nextId = ids[ids.indexOf(stepId) + 1];
            next.textContent = nextId ? 'Next: ' + stepNames[nextId] : 'Next';
          }
        }
        if (back) {
          if (i > 0) back.textContent = 'Back: ' + parts[i - 1].dataset.title;
          else {
            const stepId = back.id.replace('back_', '');
            const prevId = ids[ids.indexOf(stepId) - 1];
            back.textContent = prevId ? 'Back: ' + stepNames[prevId] : 'Back';
          }
        }
      } else {
        document.querySelectorAll('.wb-nav [id^="next_"]').forEach(function (b) {
          if (b.id) b.textContent = b.id === 'next_results' ? 'Next' : 'Next >';
        });
        document.querySelectorAll('.wb-nav [id^="back_"]').forEach(function (b) {
          if (b.id) b.textContent = b.id === 'back_data' ? '< Back' : '< Back';
        });
      }
    });
  }
  document.addEventListener('click', function (event) {
    const button = event.target.closest('[id^="next_"], [id^="back_"]');
    if (!button || layout() !== 'tabs') return;
    const card = button.closest('.wb-card');
    if (!card) return;
    const parts = Array.from(card.children).filter(function (e) { return e.classList.contains('wb-part'); });
    if (parts.length < 2) return;
    if (button.id.startsWith('next_') && card.wbActive < parts.length - 1) {
      event.preventDefault();
      event.stopImmediatePropagation();
      card.wbActive += 1;
      apply();
    } else if (button.id.startsWith('back_') && card.wbActive > 0) {
      event.preventDefault();
      event.stopImmediatePropagation();
      card.wbActive -= 1;
      apply();
    }
  }, true);
  window.wbSetLayout = function (m) { try { localStorage.setItem('wbLayout', m); } catch (e) {} apply(); };
  $(build);
  $(document).on('shiny:conditional', function () { setTimeout(apply, 0); });
})();
// keep the run log scrolled to its newest line
$(document).on('shiny:value', function(e){
  if (e.name === 'run_log') setTimeout(function(){ const el = document.getElementById('run_log'); if (el) el.scrollTop = el.scrollHeight; }, 0);
});
Shiny.addCustomMessageHandler('wb-stepper', function(m){
  for (const [id, cls] of Object.entries(m)) {
    const b = document.getElementById('go_' + id); if (!b) continue;
    b.classList.remove('done','todo','current'); const t = (cls || '').split(' ').filter(Boolean); if (t.length) b.classList.add(...t);
  }
});

// The tour navigates between existing panels, but never activates analysis or run controls.
(function () {
  const steps = [
    ['data', 'go_data', 'Input data', 'The numbered buttons move between the seven stages. Start here to review the example files.'],
    ['data', 'survey_path', 'Survey file', 'The survey contains observed household welfare and characteristics. The example is already loaded.'],
    ['data', 'census_path', 'Census file', 'The census supplies characteristics for the population to be estimated. The example census contains simulated households.'],
    ['data', 'census_rows', 'What is a census row?', 'Choose household or person. Household size is used to count people only for household rows.'],
    ['data', 'read_files', 'Read the files', 'Click this to read the selected files and populate variable choices. Check the row counts above it.'],
    ['data', 'section:Area code', 'Area code section', 'Select this section to configure how places in the survey and census are linked.'],
    ['data', 'area_mode', 'Area codes', 'The area code links the survey, census and map. Choose an existing code or build one from administrative parts.'],
    ['data', 'area', 'Matching area code', 'HID is the example code. The levels below explain how its digits identify municipalities and counties.'],
    ['data', 'go_vars', 'Map variables', 'This button opens the next stage, where survey and census columns are assigned their roles.'],
    ['vars', 'section:Variables', 'Variables section', 'This section assigns roles to columns from the survey and census.'],
    ['vars', 'welfare', 'Welfare variable', 'Choose per-person welfare from the survey. The example uses lnpcexp, which is already in logs.'],
    ['vars', 'welfare_log', 'Already in logs', 'Tick this only when the input welfare variable is already logged. This is separate from the model transformation.'],
    ['vars', 'survey_weight', 'Survey weights', 'Sampling weights describe how many households each survey observation represents.'],
    ['vars', 'uniqid', 'Census household ID', 'Choose a unique identifier for census rows so the simulation can distinguish households.'],
    ['vars', 'area_means', 'Area means', 'Optional census averages describe local conditions and can be added to the model as covariates.'],
    ['vars', 'covariates', 'Covariates', 'These predictors should measure the same thing in the survey and census. The example already has a selection.'],
    ['vars', 'section:Compare survey and census', 'Comparison section', 'Open this section to check whether the survey and census covariates are comparable.'],
    ['vars', 'cmp_btn', 'Compare survey and census', 'Click Compare covariates to check distributions and flagged differences. Review important discrepancies.'],
    ['vars', 'go_model', 'Model', 'Move to the model stage to choose a method and inspect the fitted model.'],
    ['model', 'section:Model settings', 'Model settings section', 'This section controls the estimation method and welfare transformation.'],
    ['model', 'method', 'Estimation method', 'Choose the SAE method. The example uses CensusEB with Henderson III fitting.'],
    ['model', 'transform', 'Model transformation', 'This transforms the welfare input for modeling; it is not the same as marking already logged welfare.'],
    ['model', 'section:Model check', 'Model check section', 'Open this section to fit and inspect the survey model before simulation.'],
    ['model', 'fit_btn', 'Fit model', 'Click Fit model to review coefficients, diagnostics and warnings before running the full simulation.'],
    ['model', 'select_btn', 'Select covariates', 'Optional selection proposes variables. Review the result and apply it explicitly if appropriate.'],
    ['model', 'section:Assumption checks', 'Assumption checks section', 'This section contains the Lao-style diagnostics for the fitted model.'],
    ['model', 'lao_btn', 'Assumption checks', 'Click Run the checks to examine normality, survey-versus-census predictions and twentile performance.'],
    ['model', 'go_sim', 'Indicators and simulation', 'Here you choose poverty measures, levels and simulation settings.'],
    ['sim', 'indicators', 'Indicators', 'Select measures such as poverty headcount and poverty gap. The example already selects indicators.'],
    ['sim', 'plines', 'Poverty line', 'The line is the welfare threshold for poverty, in the same units as welfare in levels.'],
    ['sim', 'aggids', 'Aggregation levels', 'Digits dropped from the area code determine the geographic levels in the output.'],
    ['sim', 'mcrep', 'Monte Carlo replications', 'These draws determine the simulated point estimates. Ten is useful for practice, not final reporting.'],
    ['sim', 'bsrep', 'Bootstrap replications', 'Bootstrap repetitions estimate uncertainty. Use more for final reporting; increasing them takes longer.'],
    ['sim', 'go_review', 'Review and check', 'Review settings and validate the data before starting a run.'],
    ['review', 'section:Summary and readiness', 'Readiness section', 'The summary and readiness section is the last check before running.'],
    ['review', 'check_btn', 'Check data readiness', 'Click this to check files, variables and settings. Fix blocking errors and review warnings.'],
    ['review', 'section:Readiness details', 'Readiness details section', 'Open this section to inspect the individual errors and warnings.'],
    ['review', 'readiness_table', 'Readiness details', 'This table lists errors, warnings and where to address them. Check again after changing settings.'],
    ['review', 'go_run', 'Run', 'After readiness passes for the current settings, go to the run page.'],
    ['run', 'run_btn', 'Run model', 'Click Run model yourself. The work runs in the background; wait for success or inspect the log if it fails.'],
    ['run', 'go_results', 'Results', 'Once the run has completed, open Results. Earlier results can remain visible until the new run finishes.'],
    ['results', 'report_area', 'Final report', 'After a successful run, download the HTML or Word report here. HTML embeds figures; Word refers to figures separately.'],
    ['results', 'res_ind', 'Result indicator', 'Choose the indicator to display in the charts, maps and tables.'],
    ['results', 'res_level', 'Result level', 'Choose the geographic level at which to review estimates and uncertainty.'],
    ['results', 'section:Map', 'Map section', 'Open the map section to explore estimates and their precision geographically.'],
    ['results', 'section:Table and downloads', 'Table and downloads section', 'This section contains estimate tables and downloadable output files.'],
    ['results', 'dl_full', 'Workbook and downloads', 'The Table and downloads section contains the full workbook, estimates and scripts.']
  ];
  let index = 0, sequence = 0, target = null, previousLayout = null, layoutChanged = false;
  const panel = () => document.getElementById('wb-tour');
  const visible = el => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

  function clearTarget() {
    if (target) target.classList.remove('wb-tour-highlight');
    target = null;
  }
  function place() {
    const box = panel(), arrow = document.getElementById('wb-tour-arrow');
    if (!box || box.style.display === 'none') return;
    if (!visible(target)) {
      arrow.style.display = 'none';
      box.style.top = '12px'; box.style.left = Math.max(12, window.innerWidth - box.offsetWidth - 12) + 'px';
      return;
    }
    const r = target.getBoundingClientRect(), h = box.offsetHeight, w = box.offsetWidth;
    const below = r.bottom + 12, above = r.top - h - 12;
    const top = below + h <= window.innerHeight - 12 ? below : (above >= 12 ? above : 12);
    const left = Math.max(12, Math.min(r.left, window.innerWidth - w - 12));
    box.style.top = Math.max(12, top) + 'px';
    box.style.left = left + 'px';
    if (top === below || top === above) {
      arrow.className = 'wb-tour-arrow ' + (top === below ? 'up' : 'down');
      arrow.style.left = Math.max(left + 12, Math.min(r.left + r.width / 2 - 9, left + w - 30)) + 'px';
      arrow.style.top = (top === below ? top - 10 : top + h) + 'px';
      arrow.style.display = 'block';
    } else arrow.style.display = 'none';
  }
  async function show() {
    const serial = ++sequence, item = steps[index], box = panel();
    clearTarget();
    box.style.display = 'block';
    document.getElementById('wb-tour-progress').textContent = 'Walkthrough ' + (index + 1) + ' of ' + steps.length;
    document.getElementById('wb-tour-title').textContent = item[2];
    document.getElementById('wb-tour-description').textContent = item[3];
    document.getElementById('wb-tour-stage').value = item[0];
    document.getElementById('wb-tour-jump').value = item[0];
    const status = document.getElementById('wb-tour-status');
    status.textContent = 'Finding the control...';
    document.getElementById('wb-tour-back').disabled = index === 0;
    document.getElementById('wb-tour-next').textContent = index === steps.length - 1 ? 'Finish' : 'Next';
    place();
    const nav = document.getElementById('go_' + item[0]);
    if (nav && !nav.classList.contains('current')) nav.click();
    for (let i = 0; i < 100 && nav && !nav.classList.contains('current'); i++) {
      await wait(100);
      if (serial !== sequence) return;
    }
    const node = item[1].startsWith('section:')
      ? Array.from(document.querySelectorAll('.wb-subtabs button'))
          .find(b => visible(b) && b.textContent === item[1].slice(8))
      : document.getElementById(item[1]);
    if (node) {
      const part = node.closest('.wb-part');
      if (part && !visible(part)) {
        const bar = part.parentElement.querySelector('.wb-subtabs');
        const tab = bar && Array.from(bar.querySelectorAll('button')).find(b => b.textContent === part.dataset.title);
        if (tab) tab.click();
      }
      const candidate = node.closest('.form-group') || node.closest('.checkbox') || node;
      for (let i = 0; i < 50 && !visible(candidate); i++) {
        await wait(100);
        if (serial !== sequence) return;
      }
      if (visible(candidate)) {
        target = candidate;
        target.classList.add('wb-tour-highlight');
        target.scrollIntoView({block: 'center', inline: 'nearest'});
        status.textContent = 'Highlighted on the page. Use the control yourself, then choose Next.';
        place();
        return;
      }
    }
    status.textContent = item[1].startsWith('section:')
      ? 'This section button needs Tabs mode. Select Tabs, then choose Find control.'
      : 'This control is not available in the current settings. Use Back or Next to continue.';
    place();
  }
  function close() {
    ++sequence;
    clearTarget();
    panel().style.display = 'none';
    document.getElementById('wb-tour-arrow').style.display = 'none';
    if (previousLayout && !layoutChanged) window.wbSetLayout(previousLayout);
    previousLayout = null;
  }
  function jumpTo(stage) {
    const selected = steps.findIndex(item => item[0] === stage);
    if (selected < 0) {
      document.getElementById('wb-tour-status').textContent = 'This walkthrough stage is not available.';
      return;
    }
    index = selected;
    show();
  }
  window.wbTourStart = function () {
    if (previousLayout === null) {
      const active = document.querySelector('.wb-layout [data-layout].active');
      previousLayout = active ? active.dataset.layout : 'long';
      layoutChanged = false;
      window.wbSetLayout('tabs');
    }
    jumpTo(document.getElementById('wb-tour-stage').value);
  };
  Shiny.addCustomMessageHandler('wb-walkthrough-start', function (message) {
    document.getElementById('wb-walkthrough-controls').style.display = '';
    window.wbTourStart();
  });
  $(function () {
    document.getElementById('wb-tour-close').addEventListener('click', close);
    document.getElementById('wb-tour-back').addEventListener('click', function () {
      if (index > 0) { index--; show(); }
    });
    document.getElementById('wb-tour-show').addEventListener('click', show);
    document.getElementById('wb-tour-jump').addEventListener('change', function (e) { jumpTo(e.target.value); });
    document.getElementById('wb-tour-stage').addEventListener('change', function (e) {
      if (panel().style.display !== 'none') jumpTo(e.target.value);
    });
    document.getElementById('wb-tour-next').addEventListener('click', function () {
      if (index === steps.length - 1) close();
      else { index++; show(); }
    });
    document.getElementById('walkthrough_enabled').addEventListener('change', function (e) {
      if (!e.target.checked) close();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && panel().style.display !== 'none') close();
    });
    $(document).on('shiny:inputchanged', function (e) {
      if (e.name === 'wizard' && e.value === 'start') {
        if (panel().style.display !== 'none') close();
        document.getElementById('wb-walkthrough-controls').style.display = 'none';
        const enabled = document.getElementById('walkthrough_enabled');
        if (enabled.checked) {
          enabled.checked = false;
          $(enabled).trigger('change');
        }
      }
    });
    document.addEventListener('click', function (e) {
      if (previousLayout !== null && e.target.closest('.wb-layout [data-layout]')) layoutChanged = true;
      if (!target || !e.target.closest('.wb-steps button, .wb-subtabs button, .wb-nav button, .wb-layout button')) return;
      setTimeout(function () {
        if (target && !visible(target) && panel().style.display !== 'none') {
          document.getElementById('wb-tour-status').textContent =
            'The control is on another section. Choose Find control to return to it.';
          place();
        }
      }, 500);
    });
    window.addEventListener('resize', place);
    window.addEventListener('scroll', place, {passive: true});
  });
})();
"""


def q(tip: str):
    """Question-mark tooltip."""
    return ui.tooltip(ui.span("?", class_="wb-q"), tip, placement="right")


def lab(text: str, tip: str = "", required: bool = False):
    return ui.span(text, ui.span("*", class_="wb-req") if required else None, q(tip) if tip else None)


def sec(text: str):
    return ui.div(text, class_="wb-sec")


def note(kind: str, *content):
    return ui.div(*content, class_=f"wb-note {kind}")


HELP = {
    "steps": ("How to run a model", """
<ol><li><b>Input data</b>: the survey and the census, what one census row is, and the area code: a column, or
built from parts (province, district ...); its levels, their names, the survey-representative level and the
level of model groups.</li>
<li><b>Map variables</b>: welfare (and whether it is in logs), weights, household size, PSUs; how the area codes
of survey and census match at each level and where welfare differs between places; the model groups (separate
models); the covariates, with their survey-census comparison.</li>
<li><b>Model</b>: the method, the transformation of welfare, the alpha model; the model check, covariate selection,
stability and the assumption checks (normality, x'b, twentile, transformations compared).</li>
<li><b>Indicators &amp; simulation</b>: indicators, poverty lines, aggregation levels, replications.</li>
<li><b>Review &amp; check</b>: read the summary and press <i>Check data readiness</i>.</li>
<li><b>Run</b>: the run continues in the background; Stop ends it.</li>
<li><b>Results</b>: first the survey vs the model where the survey is representative; headline numbers (rate and
number of poor), area estimates with intervals, maps, files, scripts and the report (HTML, Word). <i>Compare runs</i>
puts runs with different settings side by side; <i>All results (.zip)</i> holds everything: the full workbook
(area codes by level, covariate comparisons, model, assumption checks, estimates, direct vs model), maps and
figures, report and scripts.</li></ol>
<p><b>Layout.</b> <i>Long page</i> shows each step in full; <i>Tabs</i> (top right) turns the parts of a step
into sub-tabs. The choice is kept in this browser.</p>
<p><b>Walkthrough.</b> Choose <i>Start guided Albania example</i> on the start page for a pointing tour
of the controls; you can jump to any stage and close it at any time.</p>
<p>You can move freely between steps. Only Run waits for a readiness check without errors, and any
change to the settings asks for a new check.</p>"""),
    "methods": ("Methods", """
<ul><li><b>CensusEB, Henderson III fit</b> (sae sim h3): empirical best predictions for every census household,
parametric bootstrap MSE (Corral, Molina and Nguyen 2021). The recommended default.</li>
<li><b>CensusEB, ELL fit</b> (sae sim elleb): the same with the ELL variance decomposition.</li>
<li><b>EB, one-fold nested error, REML</b> (sae sim reml): Molina and Rao (2010); with <i>appendsvy</i> the observed
survey households are combined with the simulated ones.</li>
<li><b>CensusEB, two-fold nested error</b> (sae sim reml2): area and subarea effects (Marhuenda et al. 2017).</li>
<li><b>ELL</b> (sae sim ell): Elbers, Lanjouw and Lanjouw (2003). Reports standard errors over simulations, not MSE.</li></ul>
<p><b>Model check (step 3).</b> R² (often 0.5 or more; below about 0.35 the estimates tend to be poor),
the area-effect share of the residual variance, coefficients, p-values and VIFs, with warnings from the
PovMap guidelines (Zhao and Lanjouw): at most √n household and √(areas) area-level covariates, VIF below 5-10,
p-values below 0.15. <i>Select covariates</i> runs <code>wbsae.model_auto</code>.</p>
<p><b>Diagnostics.</b> Area effects with ±2 SE, predicted against actual welfare, the distributions of area effects
and household errors (skewness and kurtosis; the simulation draws errors from them) and the spread of household
errors by decile of the prediction. Skewed errors point to a transformation; errors that grow with the prediction
point to the alpha model.</p>
<p><b>Stability.</b> The model is refitted 10 times, each time without a tenth of the survey areas. The check reports
how far each coefficient moves (in SE, and sign changes) and how well the left-out areas are predicted, without an
area effect as for census areas outside the survey. Unstable coefficients and biased out-of-sample predictions point
to over-fitting, often from too many area-level covariates.</p>
<p><b>Poverty profiles</b> (CensusEB and ELL, step 4): the run keeps the simulated welfare of every census household
and reports, for each category of a census variable, the share of the population, the poverty rate and the share of
the poor, by area and nationally. The ± is from the Monte Carlo draws only and is smaller than the MSE. <i>Keep the
simulated welfare</i> saves <code>draws.wbsae</code> for your own analysis.</p>
<p><b>Area means.</b> Census means by area (e.g. electricity coverage) added as covariates capture local
conditions and reduce the area effect, and so the MSE.</p>
<p><b>Benchmarking</b> (CensusEB): estimates are ratio-adjusted to direct survey estimates at a level where the
survey is representative. <b>Direct vs model</b> (results) compares both where the survey has households.
Its intervals use the survey's clusters: set <i>Survey clusters (PSU)</i> in step 2 to get them at the area level;
without it, the areas are the clusters and intervals exist only for higher levels.</p>
<p><b>Welfare scale and transformation</b> are two choices. Step 2: tick <i>Welfare is in logs</i> if the welfare
variable is ln(welfare) (sae option <i>lny</i>); estimates and poverty lines stay in welfare levels. Step 3: the
transformation applied to that variable: none; log (for welfare in levels); Box-Cox or log-shift, which choose the
parameter that removes skewness. They combine as in Stata (e.g. <i>lny bcox</i>).</p>"""),
    "areas": ("Area codes and levels", """
<p>The area code is numeric and hierarchical. Dropping its last digits gives the level above: in 10203
(leading digit 1, province 02, district 03) the code without its last 2 digits, 102, is the province, and
without its last 4, 1, the nation. A leading digit keeps leading zeros (province 01).</p>
<p><b>Building the code.</b> When the files hold province, district ... in separate columns (named differently
in the survey and the census if needed), step 1 builds the code: leading digit × 10<sup>digits</sup> + each part
in its digits. It equals padding the parts with zeros and joining them, and the scripts do the same.</p>
<p><b>Levels.</b> Name the levels once (digits dropped and names); the names appear in every menu, table and map.
The <i>survey-representative level</i> is where the survey's own estimates are reliable (often province or
region): results are checked against the survey there first. <i>Model groups</i>: one national model, or
separate models for groups of units at a level (guide: Separate models by group).</p>
<p><b>Survey vs census (step 2).</b> The top administrative level should be identical in both files. Survey
codes missing from the census are coding mismatches and must be fixed. Census units without survey households
are normal: their estimates rely on the census covariates. <i>Welfare variance between units</i> shows where
location matters: a large share at province level argues for province area means or separate models.</p>"""),
    "groups": ("Separate models by group", """
<p>As in the Lao poverty map, the welfare model can be estimated separately for groups of places, e.g. one model
per province, or for pooled small provinces. Each model has its own covariates, comparison, transformation and
alpha model; the method, indicators and replications are shared.</p>
<ol><li><b>Step 1</b>: choose the level of the groups under <i>Model groups</i> (often the survey-representative
level).</li>
<li><b>Step 2, Model groups</b>: one line per model, <code>name: unit, unit ...</code> with the units at that level;
<i>One model per unit</i> fills it. Pool units with few survey households (rule of thumb: at least 300 per model)
or few areas.</li>
<li><b>Settings for</b> (steps 2 and 3): pick a model; the covariates, area means, comparison, model check,
selection, stability, transformation and checks then belong to it and use only its data. <i>Copy current settings
to all models</i> is a shortcut.</li>
<li><b>Review</b>: the readiness check fits every model; one that cannot be estimated (area-effect variance at or
below zero, typical with very few areas) blocks the run.</li></ol>
<p><b>Recombination.</b> Units at or below the group level take their own model's estimates. Units above it
(region, nation) combine the groups inside them, weighted by population; their MSE is Σ (N<sub>g</sub>/N)²
MSE<sub>g</sub> (separate models are independent). Mean welfare and FGT measures combine exactly; Gini and GE are
not additive and are left empty above the group level. The scripts run each model and the same recombination;
each model's own estimates, workbook and scripts are in <code>models/</code> of the run folder.</p>"""),
    "lao": ("Assumption and fit checks", """
<p>From the Lao poverty map report (Figures 1-5), for each model (step 3, <i>Assumption checks</i>, and in the
workbook and report):</p>
<ul><li><b>Normality</b> of welfare on the model scale, of the household residuals and of the area effects:
density with the normal curve, P-P and Q-Q plots, Shapiro-Wilk (5,000 values at most) and Jarque-Bera. In large
samples the tests reject almost any departure; judge by the shape (skewness within ±0.5, excess kurtosis within
±1).</li>
<li><b>x'b check</b>: the linear prediction by 100 quantiles in the survey and in the census. If the covariates
mean the same in both, the curves overlap; gaps at the ends show where the census goes beyond the survey.</li>
<li><b>Twentile check</b>: lines at the 5th ... 95th percentiles of the survey; the model's share below each line
minus the survey's (points and relative). <i>In-sample</i> uses each survey area's own effect, as in the Lao
do-files, and flatters the model; <i>out-of-sample</i> refits without a tenth of the areas at a time and predicts
them as unsampled areas are predicted.</li>
<li><b>Compare transformations</b>: the fit and the checks for each transformation (Lao Table 2). For final
estimates by transformation, save a run with each and use <i>Compare runs</i>.</li></ul>"""),
    "checks": ("Data readiness checks", """
<ul><li>Files can be read; the census has more rows than the survey.</li>
<li>Variables exist and are numeric; weights and household sizes are positive.</li>
<li>Household or person rows agree with the household size variable.</li>
<li>The census id is unique; area codes are positive whole numbers with the same number of digits.</li>
<li>Every survey area is in the census; sampled and out-of-sample areas are counted.</li>
<li>Covariates measure the same thing in survey and census: means (standardised difference above 0.2),
distributions (Kolmogorov-Smirnov) or category shares, flagged only when larger than survey sampling error explains
(survey PSUs, or else areas, as clusters); census values outside the survey's range. Step 2 shows the full
comparison of every variable in both files, also by domain; tick variables there and click <i>Use ticked as
covariates</i> to set the covariate list.</li>
<li>Rows lost to missing values in any model variable, overall and by area; survey areas that become out of
sample.</li>
<li>Census expansion factor (census samples) and household size are positive; area-mean variables exist.</li>
<li>No more area-mean covariates than √(number of survey areas).</li>
<li>Benchmarking: survey weight present; benchmark level not finer than the estimates; enough survey
households per benchmark unit.</li>
<li>The welfare scale and transformation suit the welfare variable (values that look like logs, no log of a log,
positive values for Box-Cox and log).</li>
<li>Poverty lines are within the range of welfare; aggregation levels fit the area code.</li></ul>
<p><b>ERROR</b> lines must be fixed before the run. <b>WARNING</b> and <b>INFO</b> lines are for review.</p>"""),
}
