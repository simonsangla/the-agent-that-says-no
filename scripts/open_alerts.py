"""Open one GitHub issue per refused metric (no secret: the workflow's own token), close it when the metric is served again.
Usage: python scripts/open_alerts.py registry.json RUN_URL   (REST only through `gh api`)."""
import json
import subprocess
import sys
from pathlib import Path

LABEL = "agent-alert"
PREFIX = "Agent refuses: "


def plan(registry: dict, open_issues: dict):
    """open_issues: {title: number}. Returns (to_open [(title, reason)], to_close [number])."""
    to_open, to_close = [], []
    for metric, r in sorted(registry.items()):
        title = PREFIX + metric
        if r["status"] == "refused" and title not in open_issues:
            to_open.append((title, r["reason"]))
        elif r["status"] == "served" and title in open_issues:
            to_close.append(open_issues[title])
    return to_open, to_close


def main(registry_path: str, run_url: str) -> int:
    p = Path(registry_path)
    if not p.exists():
        print("no registry: no alert to raise")
        return 0

    def gh(*a):
        return subprocess.run(["gh", *a], capture_output=True, text=True, check=True).stdout
    registry = json.loads(p.read_text())
    listing = gh("api", f"repos/{{owner}}/{{repo}}/issues?state=open&labels={LABEL}&per_page=100", "--paginate", "--jq", ".[]")
    issues = [json.loads(l) for l in listing.splitlines() if l.strip()]
    open_issues = {i["title"]: i["number"] for i in issues if "pull_request" not in i}
    to_open, to_close = plan(registry, open_issues)
    for title, reason in to_open:
        body = (f"The agent refused to answer on this metric and recorded the gap.\n\n**Why:** {reason}\n\n"
                f"Check run: {run_url}\n\nThis issue closes by itself when the metric is served again.")
        gh("api", "-X", "POST", "repos/{owner}/{repo}/issues", "-f", f"title={title}", "-f", f"body={body}", "-f", f"labels[]={LABEL}")
        print(f"alert opened: {title}".replace("::", ": :"))
    for number in to_close:
        gh("api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/issues/{number}", "-f", "state=closed")
        print(f"alert closed: #{number}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
