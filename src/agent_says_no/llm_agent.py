"""An agent that writes its own SQL from the semantic file, runs it read-only in DuckDB, and returns the number."""
import re
import duckdb

SYSTEM = (
    "You answer business questions with ONE read-only DuckDB SQL SELECT over the table metrics(metric, actual_value). "
    "Use only the metric names in the semantic file below. Reply with the SQL only, no prose, no markdown.\n\n"
)


class SqlWriter:
    def write_sql(self, question: str, semantic: str) -> str:  # pragma: no cover - interface
        raise NotImplementedError


class ClaudeSqlWriter(SqlWriter):
    """Calls the model through an injected Anthropic client (created with federation in CI, never with a key here)."""

    def __init__(self, client, model: str = "claude-haiku-5-5"):
        self.client, self.model = client, model

    def write_sql(self, question, semantic):
        m = self.client.messages.create(
            model=self.model, max_tokens=300, system=SYSTEM + semantic,
            messages=[{"role": "user", "content": question}],
        )
        text = next(b.text for b in m.content if b.type == "text")
        return text.strip().strip("`").removeprefix("sql").strip()


_READ = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


class LLMAgent:
    def __init__(self, db, semantic: str, writer: SqlWriter):
        self.db, self.semantic, self.writer = db, semantic, writer

    def answer(self, question: str) -> float | None:
        sql = self.writer.write_sql(question, self.semantic).strip().rstrip(";")
        if ";" in sql or not _READ.match(sql):
            return None  # one read statement only
        con = duckdb.connect(str(self.db), read_only=True)
        try:
            row = con.execute(sql).fetchone()
        except duckdb.Error:
            return None
        finally:
            con.close()
        if not row or row[0] is None:
            return None
        return float(row[0])
