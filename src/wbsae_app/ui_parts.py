"""Styles, small UI helpers, the front-page illustration and the help texts."""
from __future__ import annotations

from shiny import ui

NAVY, NAVY2, CYAN = "#0b2350", "#123a7a", "#25b5e6"

CSS = f"""
:root{{--navy:{NAVY};--navy2:{NAVY2};--cyan:{CYAN};--ok:#1f7a3a;--okbg:#e6f4ea;--warn:#8a6100;--warnbg:#fff6dc;
  --err:#b3261e;--errbg:#fdecea;--line:#e3e8f0;--muted:#5f6b7a;--bg:#f4f6fa}}
body{{background:var(--bg);font-family:"Segoe UI",Inter,system-ui,-apple-system,Roboto,Arial,sans-serif;color:#1c2530}}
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
.wb-stephead{{display:flex;gap:.8rem;align-items:flex-start;margin-bottom:.8rem}}
.wb-stephead .n{{width:2rem;height:2rem;border-radius:50%;background:var(--navy2);color:#fff;display:flex;
  align-items:center;justify-content:center;font-weight:600;flex:none}}
.wb-stephead h5{{margin:0;font-weight:600}} .wb-stephead p{{margin:0;color:var(--muted);font-size:.88rem}}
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
/* front page */
.wb-hero{{background:radial-gradient(circle at 80% 30%,#1d4f9c 0,var(--navy) 55%);color:#fff;border-radius:.8rem;
  padding:2.6rem 2.6rem 1.6rem;display:grid;grid-template-columns:1.1fr 1fr;gap:1rem;align-items:center}}
.wb-hero .kick{{font-size:.72rem;letter-spacing:.18em;color:#9fc3f0;text-transform:uppercase}}
.wb-hero h1{{font-weight:700;font-size:2.5rem;line-height:1.12;margin:.5rem 0 .8rem}}
.wb-hero p{{color:#c9d6ee;max-width:34rem}}
.wb-hero .btn-cta{{background:var(--cyan);border:none;color:#06213f;font-weight:600}}
.wb-hero .btn-ghost{{background:transparent;border:1px solid rgba(255,255,255,.45);color:#fff}}
.wb-feat{{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem;margin-top:1.6rem;grid-column:1/3}}
.wb-feat div{{border:1px solid rgba(255,255,255,.18);border-radius:.5rem;padding:.8rem 1rem;background:rgba(255,255,255,.04)}}
.wb-feat b{{display:block;font-size:.95rem}} .wb-feat span{{font-size:.8rem;color:#b9c7e3}}
.wb-load{{margin-top:1rem}}
"""

JS = """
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


def hero_svg() -> ui.HTML:
    """Original illustration: a mosaic of small areas with point estimates and intervals."""
    import random
    rnd = random.Random(7)
    cells = []
    for r in range(7):
        for c in range(9):
            if rnd.random() < 0.18:
                continue
            x, y = 20 + c * 44 + (r % 2) * 22, 20 + r * 40
            o = 0.12 + 0.55 * rnd.random()
            cells.append(f'<rect x="{x}" y="{y}" width="38" height="34" rx="5" fill="#5fb6ff" fill-opacity="{o:.2f}"/>')
    pts = []
    for i in range(9):
        x, y, h = 60 + i * 42, 70 + 150 * rnd.random(), 18 + 30 * rnd.random()
        pts.append(f'<line x1="{x}" x2="{x}" y1="{y-h:.0f}" y2="{y+h:.0f}" stroke="#bfe6ff" stroke-width="2"/>'
                   f'<circle cx="{x}" cy="{y:.0f}" r="5" fill="#25b5e6" stroke="#fff" stroke-width="1.5"/>')
    return ui.HTML(f'<svg viewBox="0 0 440 320" width="100%" role="img" aria-label="Small areas with estimates '
                   f'and their uncertainty">{"".join(cells)}{"".join(pts)}</svg>')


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
<p><b>Walkthrough.</b> A screen-by-screen guide is kept in
<code>docs/walkthrough/walkthrough.md</code>. Rerun
<code>python scripts/make_walkthrough.py</code> after UI changes; add <code>--video</code> to record a WebM.</p>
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
