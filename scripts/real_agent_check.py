"""One real question to the model (no key: workload identity federation), SQL run read-only in DuckDB, checked against the signed expected value."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent_says_no.compare import within_tolerance  # noqa: E402
from agent_says_no.llm_agent import ClaudeSqlWriter, LLMAgent  # noqa: E402


def check(db, semantic, question, expected, tolerance, writer):
    got = LLMAgent(db, semantic, writer).answer(question)
    return {"question": question, "got": got, "expected": expected, "ok": within_tolerance(expected, got, tolerance)}


def main(argv):
    from anthropic import Anthropic, IdentityTokenFile, WorkloadIdentityCredentials
    db = Path(argv[1])
    semantic = (ROOT / "agent" / "semantic_model.yaml").read_text()
    client = Anthropic(credentials=WorkloadIdentityCredentials(
        identity_token_provider=IdentityTokenFile(os.environ["RUNNER_TEMP"] + "/id-token"),
        federation_rule_id=os.environ["ANTHROPIC_FEDERATION_RULE_ID"],
        organization_id=os.environ["ANTHROPIC_ORGANIZATION_ID"],
        service_account_id=os.environ["ANTHROPIC_SERVICE_ACCOUNT_ID"],
        workspace_id=os.environ["ANTHROPIC_WORKSPACE_ID"]))
    # one question per run (the ask is revenue, the signed value is 417.0 with tolerance 1%)
    result = check(db, semantic, "What is our total revenue in euros?", 417.0, 0.01, ClaudeSqlWriter(client))
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
