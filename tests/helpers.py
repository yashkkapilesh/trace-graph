from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from trace_graph.engine import Analysis, analyze, build_graph

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = ROOT / "examples" / "workspace"


@lru_cache(maxsize=1)
def example() -> Analysis:
    return analyze(build_graph([WORKSPACE]))


def write(base: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return base


MINI = {
    "spec.md": "# PRD: Mini\n\n- **REQ-1** Export the invoice list as CSV.\n"
               "  Evidence: notes.md:3\n- **REQ-2** Archive old invoices automatically.\n",
    "notes.md": "# Interview 01: Sam, finance lead\n\n"
                "> \"I export the invoice list to CSV every Friday for our accountant.\"\n",
    "issues.csv": ("ID,Title,Description,Status\n"
                   "FIN-1,CSV export of invoices,Implements REQ-1,Done\n"
                   "FIN-2,Fix typo in footer,,Done\n"),
    "pulls.json": '[{"number": 7, "title": "Invoice CSV export", "body": "Closes FIN-1", '
                  '"merged_at": "2026-11-01T00:00:00Z"}]',
    "tests/test_invoices.py": "def test_invoice_csv_export():\n    # covers: REQ-1\n    pass\n",
    "CHANGELOG.md": "# Changelog\n\n## [1.2.0] - 2026-11-02\n\n- Invoice CSV export (#7)\n",
}
