"""Zero-token decision: may this PR merge by itself once CI is green? Fail closed, no LLM."""
import json
import subprocess
import sys

PROTECTED_PREFIXES = (".claude/settings.json", ".claude/hooks/", ".github/workflows/", "scripts/automerge_decide.py")
MIGRATION_MARKERS = ("migration",)


def decide(files, labels, draft, deleted=()):
    if draft:
        return False, "draft"
    if "keep" in labels:
        return False, "label keep"
    if not files:
        return False, "no changed files listed (fail closed)"
    if deleted:
        return False, f"deletion: {deleted[0]}"
    for f in files:
        if f.startswith(PROTECTED_PREFIXES):
            return False, f"protected path: {f}"
        if any(m in f.lower() for m in MIGRATION_MARKERS):
            return False, f"migration path: {f}"
    return True, "eligible"


def main(pr: str) -> int:
    def gh(*a):
        return subprocess.run(["gh", *a], capture_output=True, text=True, check=True).stdout
    info = json.loads(gh("pr", "view", pr, "--json", "isDraft,labels,headRefOid,state"))
    files = json.loads(gh("api", f"repos/{{owner}}/{{repo}}/pulls/{pr}/files", "--paginate"))
    ok, why = decide([f["filename"] for f in files], [l["name"] for l in info["labels"]], info["isDraft"],
                     [f["filename"] for f in files if f["status"] == "removed"])
    print(f"PR {pr}: {'MERGE' if ok else 'MANUAL'} ({why})")
    if ok and info["state"] == "OPEN":
        gh("pr", "merge", pr, "--merge", "--match-head-commit", info["headRefOid"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
