"""The public page: the story in plain words, with the real recorded runs and a diagram drawn from the dbt manifest.
Usage: python scripts/build_story.py manifest.json runs.json out.html  (runs.json = {"clean": ..., "drill": ...} from collect_runs)."""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_site import _layers  # noqa: E402

KINDS = ("seed", "model", "test")
LABELS = {
    "golden_questions": "Expected results, set by the business",
    "metric_definitions": "Definitions and owners, set by the business",
    "rentals": "Rental data",
    "metrics": "Figures computed from the data",
    "golden_check": "Figures compared with expected results",
    "agent_semantic": "Reference file for the assistant",
    "assert_warehouse_matches_golden": "Check: figures match expected results",
    "assert_every_golden_metric_is_defined": "Check: every question has a definition",
    "ai_agent": "The assistant",
}


def _label(name):
    return LABELS.get(name, name.replace("_", " ").capitalize())


def graph_from_manifest(manifest: dict):
    """Nodes and edges straight from manifest.json: seeds, models, tests and exposures (the assistant)."""
    found = {}
    for uid, n in manifest.get("nodes", {}).items():
        if n.get("resource_type") in KINDS and not n.get("test_metadata"):  # generic column checks (not_null, unique) would bury the story
            found[uid] = {"name": n["name"], "kind": n["resource_type"], "deps": n.get("depends_on", {}).get("nodes", [])}
    for uid, n in manifest.get("exposures", {}).items():
        found[uid] = {"name": n["name"], "kind": "exposure", "deps": n.get("depends_on", {}).get("nodes", [])}
    edges = [(found[d]["name"], n["name"]) for n in found.values() for d in n["deps"] if d in found]
    return [{"name": n["name"], "kind": n["kind"]} for n in found.values()], edges


def _diagram(manifest):
    nodes, edges = graph_from_manifest(manifest)
    kind = {n["name"]: n["kind"] for n in nodes}
    depth = _layers(edges) if edges else {}
    for n in kind:
        depth.setdefault(n, 0)
    if not kind:
        return '<svg viewBox="0 0 10 10" role="img" aria-label="No steps found"></svg>'
    cols = {}
    for n, d in sorted(depth.items()):
        cols.setdefault(d, []).append(n)
    w, h, gx, gy = 190, 44, 50, 18
    pos = {n: (10 + d * (w + gx), 10 + i * (h + gy)) for d, ns in cols.items() for i, n in enumerate(ns)}
    width = 20 + (max(cols) + 1) * (w + gx) - gx
    height = 20 + max(len(v) for v in cols.values()) * (h + gy) - gy
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Flow from the business rules and the data, through the computed figures and the checks, to the assistant">']
    for a, b in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        out.append(f'<path class="ed" d="M{x1 + w} {y1 + h / 2} C{x1 + w + gx / 2} {y1 + h / 2} {x2 - gx / 2} {y2 + h / 2} {x2} {y2 + h / 2}"/>')
    for n, (x, y) in pos.items():
        cls = {"test": "nd chk", "exposure": "nd ag"}.get(kind[n], "nd")
        label = html.escape(_label(n))
        words, line1 = label.split(" "), ""
        lines = []
        for wd in words:
            if len(line1) + len(wd) > 26:
                lines.append(line1.strip()); line1 = ""
            line1 += wd + " "
        lines.append(line1.strip())
        out.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>')
        for i, ln in enumerate(lines[:3]):
            out.append(f'<text x="{x + 8}" y="{y + 17 + i * 14}">{ln}</text>')
    out.append("</svg>")
    return "\n".join(out)


def _e(x):
    return html.escape(str(x))


def render_story(manifest: dict, runs: dict) -> str:
    clean, drill = runs["clean"], runs["drill"]
    bad = next((m for m, r in drill["registry"].items() if r["status"] == "refused"), None)
    q = next((q for q, r in drill["replies"].items() if r["refused"]), next(iter(drill["replies"])))
    metric = bad or "total_revenue_eur"
    ok_reply, bad_reply = clean["replies"][q], drill["replies"][q]
    if ok_reply["refused"] or not bad_reply["refused"]:
        raise ValueError("the recorded runs do not show a clean answer and a drift refusal: not publishing a misleading page")
    fig_ok, fig_bad = clean["figures"][metric], drill["figures"][metric]
    flag = drill["flags"][0] if drill["flags"] else None
    served_clean = sum(1 for r in clean["registry"].values() if r["status"] == "served")
    served_drill = sum(1 for r in drill["registry"].values() if r["status"] == "served")
    n = len(clean["registry"])
    alert = (f'<div class="alert"><b>Alert:</b> the gap is recorded for the data owner ({_e(fig_bad)} against {_e(fig_ok)}). On the main branch, a gap also opens a GitHub issue.</div>'
             if flag else "")
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The agent that says no</title>
<meta name="description" content="An AI assistant that refuses to answer when its numbers drift from what the business agreed, and raises the alarm.">
<style>
:root{{color-scheme:light dark;--bg:#fafaf8;--fg:#1c1c1a;--mut:#5c5c57;--acc:#1f5fa8;--line:#e3e2dc;--ok:#0a6b2d;--no:#b00020;--okbg:#e6f3ea;--nobg:#fbe9ec;--warn:#8a5a00;--warnbg:#fff1d6}}
@media (prefers-color-scheme:dark){{:root{{--bg:#141413;--fg:#ecebe6;--mut:#a5a39b;--acc:#7fb0ea;--line:#2e2d2a;--ok:#6fd08c;--no:#ff8a9b;--okbg:#17301f;--nobg:#3a1a20;--warn:#f0c060;--warnbg:#3a2e10}}}}
*{{box-sizing:border-box}}html{{-webkit-text-size-adjust:100%}}
body{{margin:0;background:var(--bg);color:var(--fg);font:17px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
main{{max-width:56rem;margin:0 auto;padding:3rem 1.25rem 4rem}}
.kicker{{color:var(--mut);font-size:.9rem;margin:0 0 1rem}}
h1{{font-size:clamp(1.7rem,5vw,2.4rem);line-height:1.2;margin:0 0 1rem}}h2{{font-size:1.2rem;margin:0 0 .6rem}}
section{{padding:1.5rem 0;border-top:1px solid var(--line)}}a{{color:var(--acc);text-underline-offset:2px}}
.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem;margin:1rem 0}}
@media(max-width:44rem){{.steps,.cases{{grid-template-columns:1fr!important}}}}
.step{{border:1px solid var(--line);border-radius:12px;padding:1rem}}
.step .no{{width:2rem;height:2rem;border-radius:50%;background:var(--fg);color:var(--bg);display:grid;place-items:center;font-weight:700;margin-bottom:.5rem}}
.step h3{{margin:0 0 .3rem;font-size:1.05rem}}.step p{{margin:0;font-size:.95rem}}
.tag{{display:inline-block;margin-top:.6rem;padding:.1rem .5rem;border-radius:999px;font-size:.78rem;font-weight:650;background:var(--okbg);color:var(--ok)}}
.cases{{display:grid;grid-template-columns:1fr 1fr;gap:1rem}}
.case{{border:2px solid var(--line);border-radius:12px;padding:1rem}}.case.ok{{border-color:var(--ok)}}.case.no{{border-color:var(--no)}}
.case h3{{margin:0 0 .5rem;font-size:1rem}}
.lbl{{color:var(--mut);font-size:.8rem;text-transform:uppercase;letter-spacing:.04em;margin-top:.8rem}}
.big{{font-size:1.9rem;font-weight:650;font-variant-numeric:tabular-nums}}
.reply{{background:var(--line);border-radius:10px;padding:.6rem .8rem;font-size:.95rem}}
.state{{display:inline-block;padding:.15rem .7rem;border-radius:999px;font-weight:650;font-size:.9rem}}
.served{{background:var(--okbg);color:var(--ok)}}.refused{{background:var(--nobg);color:var(--no)}}
.alert{{margin-top:.8rem;padding:.6rem .8rem;border-radius:10px;border:2px dashed var(--warn);background:var(--warnbg);font-size:.92rem}}
.mut{{color:var(--mut);font-size:.9rem}}
svg{{width:100%;height:auto;display:block}}svg text{{fill:var(--fg);font:12px system-ui,sans-serif}}
.nd{{fill:var(--bg);stroke:var(--line);stroke-width:1.5}}.nd.chk{{stroke:var(--warn);stroke-width:2}}.nd.ag{{stroke:var(--acc);stroke-width:2.5}}
.ed{{stroke:var(--mut);stroke-width:1.5;fill:none;opacity:.7}}
</style></head><body><main>
<p class="kicker">The agent that says no · open source · made-up bike-rental figures · runs on a laptop</p>
<h1>An AI assistant that refuses to answer when its numbers drift, and raises the alarm.</h1>
<p>A wrong number from an assistant is worse than no number. So the business decides what the right answers are, and after every change the assistant is checked against them. If it would say something wrong, it says no instead.</p>
<section><h2>How it works</h2>
<div class="steps">
<div class="step"><div class="no">1</div><h3>The business sets the rules</h3><p>For each question, the business writes the expected result and how much difference is acceptable.</p><span class="tag">Working today</span></div>
<div class="step"><div class="no">2</div><h3>The assistant is set up from those rules</h3><p>Its reference file and its instructions are generated from the same rules. The simulated assistant only answers the questions listed there. They are not loaded into Snowflake.</p><span class="tag">Working today</span></div>
<div class="step"><div class="no">3</div><h3>Every change is checked</h3><p>Each time the data or the code changes, the assistant is asked every question and its answers are compared with the expected results. On the main branch, a gap also opens a GitHub issue for the data owner.</p><span class="tag">Working today</span></div>
</div></section>
<section><h2>The flow, drawn from the project itself</h2>
{_diagram(manifest)}
<p class="mut">This diagram is generated from the project's own description at every build, so a new step shows up here by itself. Boxes outlined in amber are checks; the blue box is the assistant. When a comparison fails, the assistant refuses that question.</p></section>
<section><h2>Same question, two situations</h2>
<p class="mut">Question: <b>{_e(q)}</b> The business expects <b>{_e(fig_ok)}</b>.</p>
<div class="cases">
<div class="case ok"><h3>Case 1 · The figures are clean</h3>
<div class="lbl">Figure in the data</div><div class="big">{_e(fig_ok)}</div>
<div class="lbl">What the assistant says</div><div class="reply">{_e(ok_reply["text"])}</div>
<div class="lbl">Outcome</div><span class="state served">ANSWERED</span>
<p class="mut" style="margin:.6rem 0 0">The comparison with the expected results passes. {served_clean} of {n} questions are answered.</p></div>
<div class="case no"><h3>Case 2 · One price is wrong in the data</h3>
<div class="lbl">Figure in the data</div><div class="big">{_e(fig_bad)}</div>
<div class="lbl">What the assistant says</div><div class="reply">{_e(bad_reply["text"])}</div>
<div class="lbl">Outcome</div><span class="state refused">REFUSED</span> <span class="mut">and the gap is recorded</span>
{alert}
<p class="mut" style="margin:.6rem 0 0">The comparison with the expected results fails. {served_drill} of {n} questions are still answered.</p></div>
</div>
<p class="mut">Both columns are the real output of the project's code, recorded during this build: once on clean figures, once on a copy where one rental price was changed. The assistant is simulated with fixed behaviour, not a live AI model.</p></section>
<section><h2>Code and next step</h2>
<p>Free and open, runs locally: <a href="https://github.com/simonsangla/the-agent-that-says-no">github.com/simonsangla/the-agent-that-says-no</a></p>
<p>Want this safety net in front of your own AI assistant on Snowflake? That is the AI Analytics Trust Sprint: <a href="https://simonsangla.com">simonsangla.com</a> · <a href="mailto:simonsangla@gmail.com">simonsangla@gmail.com</a></p></section>
</main></body></html>'''


def main(manifest_path, runs_path, out_path):
    manifest = json.loads(Path(manifest_path).read_text())
    runs = json.loads(Path(runs_path).read_text())
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(render_story(manifest, runs))


if __name__ == "__main__":
    main(*sys.argv[1:4])
