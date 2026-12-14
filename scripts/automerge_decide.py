"""Zero-token decision: may this PR merge by itself once CI is green? Fail closed, no LLM."""
import json
import subprocess
import sys

# Rules, hooks, CI, the gate's own tests and signed expected values: a PR that changes them is merged by a human.
PROTECTED_PREFIXES = (".claude/", ".github/", "scripts/", "tests/", "pyproject.toml",
                      "dbt_project/seeds/golden_questions.csv")
# Allowlist: everything else (any code, test, config, dbt model, new root file) is merged by a human.
ALLOWED_EXACT = {"README.md", "LICENSE", "dbt_project/seeds/rentals.csv"}
ALLOWED_DOC_SUFFIXES = (".md", ".txt", ".png")  # inert files only: nothing under docs/ is ever executed
# Generated agent files and business definitions (checked in CI by a sync test) merge when CI is green.
# NOT code: any .py under src/ runs inside the PR's own CI and the serve/refuse path (gate, compare, golden_check) is the
# judge itself, so a code PR could neutralise the tests that judge it (reviewed 2026-12-14). Code stays human-merged.
ALLOWED_CODE_EXACT = {"dbt_project/seeds/metric_definitions.csv"}
CODE_DIRS = (("agent/", (".md", ".yaml")),)
MIGRATION_MARKERS = ("migration",)
MAX_FILES = 3000  # GitHub lists at most 3000 files of a PR


def _is_doc(f):
    return f.startswith("docs/") and f.endswith(ALLOWED_DOC_SUFFIXES)


def _is_code(f):
    # direct children only: no sub-folder, so no conftest/__main__ tricks outside the listed extensions
    return any(f.startswith(d) and "/" not in f[len(d):] and f.endswith(ext) for d, ext in CODE_DIRS)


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
        if ".." in f.split("/") or not (f in ALLOWED_EXACT or f in ALLOWED_CODE_EXACT or _is_doc(f) or _is_code(f)):
            return False, f"not in allowlist: {f}"
    return True, "eligible"


def decide_files(files, labels, draft):
    """files = GitHub PR file objects. Old AND new path are checked; only added/modified are automatic."""
    paths, deleted = [], []
    for f in files:
        paths.append(f["filename"])
        if f.get("previous_filename"):
            paths.append(f["previous_filename"])
        if f.get("status") not in ("added", "modified"):
            deleted.append(f"{f.get('previous_filename') or f['filename']} ({f.get('status')})")
    return decide(paths, labels, draft, deleted)


def head_matches(ci_sha: str, pr_head_sha: str) -> bool:
    return bool(ci_sha) and ci_sha == pr_head_sha


def parse_files(text: str):
    files = [json.loads(line) for line in text.splitlines() if line.strip()]
    if len(files) >= MAX_FILES:
        raise ValueError("3000 files or more: GitHub truncates the list, manual")
    return files


def main(pr: str, ci_sha: str) -> int:
    def gh(*a):
        return subprocess.run(["gh", *a], capture_output=True, text=True, check=True).stdout
    info = json.loads(gh("pr", "view", pr, "--json", "isDraft,labels,headRefOid,state,baseRefName"))
    if info["baseRefName"] != "main":
        print(f"PR {pr}: MANUAL (base is not main)")
        return 0
    if not head_matches(ci_sha, info["headRefOid"]):
        print(f"PR {pr}: MANUAL (head moved after the tested run)")
        return 0
    files = parse_files(gh("api", f"repos/{{owner}}/{{repo}}/pulls/{pr}/files?per_page=100", "--paginate", "--jq", ".[]"))
    ok, why = decide_files(files, [l["name"] for l in info["labels"]], info["isDraft"])
    why = why.replace("::", ": :")  # no workflow-command injection through file names
    print(f"PR {pr}: {'MERGE' if ok else 'MANUAL'} ({why})")
    if ok and info["state"] == "OPEN":
        gh("pr", "merge", pr, "--merge", "--match-head-commit", ci_sha)
        # a merge made with GITHUB_TOKEN triggers no push workflow: run the gate on main explicitly
        gh("workflow", "run", "agent-gate.yml", "--ref", "main")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
