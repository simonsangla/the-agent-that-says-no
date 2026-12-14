"""Static page from what dbt already knows: lineage (manifest.json) + per-metric state (registry.json).
No framework: dbt docs stays the detailed reference (linked), this page shows the chain and who is refused."""
import html
import json
import sys
from pathlib import Path

AGENT = "agent: serve or refuse + flag"
REGISTRY = "registry.json (served / refused)"
KINDS = ("seed", "model", "test")


def edges_from_manifest(manifest: dict):
    nodes = {**manifest.get("nodes", {})}
    edges = []
    for uid, n in nodes.items():
        if n.get("resource_type") not in KINDS:
            continue
        for d in n.get("depends_on", {}).get("nodes", []):
            if d in nodes and nodes[d].get("resource_type") in KINDS:
                edges.append((d, uid))
    return edges


def _layers(edges):
    nodes = {n for e in edges for n in e}
    depth = {n: 0 for n in nodes}
    for _ in range(len(nodes)):
        for a, b in edges:
            depth[b] = max(depth[b], depth[a] + 1)
    # a source sits right before its first consumer, so no edge runs behind an unrelated box
    targets = {b for _, b in edges}
    for n in [n for n in nodes if n not in targets]:
        depth[n] = min(depth[b] for a, b in edges if a == n) - 1
    shift = min(depth.values())
    return {n: d - shift for n, d in depth.items()}


def _svg(manifest):
    edges = [(a.split(".")[-1], b.split(".")[-1]) for a, b in edges_from_manifest(manifest)]
    edges += [("golden_check", REGISTRY), (REGISTRY, AGENT)]  # cli.py builds the registry from golden_check; the serving agent reads it
    depth = _layers(edges)
    cols = {}
    for n, d in sorted(depth.items()):
        cols.setdefault(d, []).append(n)
    pos, w, h, gx, gy = {}, 230, 34, 60, 22
    for d, ns in cols.items():
        for i, n in enumerate(ns):
            pos[n] = (20 + d * (w + gx), 20 + i * (h + gy))
    width = 40 + (max(cols) + 1) * (w + gx)
    height = 40 + max(len(v) for v in cols.values()) * (h + gy)
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="lineage" width="100%">']
    for a, b in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        out.append(f'<line x1="{x1 + w}" y1="{y1 + h / 2}" x2="{x2}" y2="{y2 + h / 2}" stroke="currentColor" opacity=".5"/>')
    for n, (x, y) in pos.items():
        cls = "agent" if n == AGENT else ""
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="node {cls}"/>'
                   f'<text x="{x + 8}" y="{y + h / 2 + 4}" font-size="12">{html.escape(n)}</text>')
    out.append("</svg>")
    return "\n".join(out)


def render_site(manifest: dict, registry: dict, docs_link: bool = True) -> str:
    if registry:
        rows = "\n".join(
            f'<tr class="{html.escape(r["status"])}"><td>{html.escape(m)}</td><td>{html.escape(r["status"].upper())}</td><td>{html.escape(r["reason"])}</td></tr>'
            for m, r in sorted(registry.items()))
        table = f"<table><tr><th>metric</th><th>state</th><th>why</th></tr>{rows}</table>"
    else:
        table = "<p>No registry found: the agent serves nothing (fail closed).</p>"
    link = '<p><a href="dbt-docs/index.html">dbt docs (full lineage, columns, tests)</a></p>' if docs_link else ""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The agent that says no</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#111;background:#fff}}
@media(prefers-color-scheme:dark){{body{{color:#eee;background:#111}}}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #8884;padding:.4rem;text-align:left}}
tr.refused td:nth-child(2){{color:#b00020;font-weight:600}}tr.served td:nth-child(2){{color:#0a6b2d;font-weight:600}}
.node{{fill:Canvas;stroke:currentColor}}.agent{{stroke-width:2.5}}text{{fill:currentColor}}</style>
<h1>The agent that says no</h1>
<h2>From signed expected values to a refusal</h2>
{_svg(manifest)}
<h2>State of each metric</h2>
{table}
{link}
</html>"""


def main(manifest_path, registry_path, out_path, docs_link=True):
    manifest = json.loads(Path(manifest_path).read_text())
    p = Path(registry_path)
    registry = json.loads(p.read_text()) if p.exists() else {}
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(render_site(manifest, registry, docs_link))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--public"]
    main(*args[:3], docs_link="--public" not in sys.argv)
