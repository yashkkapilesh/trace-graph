"""Walk input paths, pick a parser per file, collect nodes and raw references.

Inputs are untrusted: files are read as text only (never imported or executed), symlinks
and hidden or vendored folders are skipped, and sizes are capped.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .models import REQUIREMENT, Graph, RawRef, SourceFile
from .sources import Context, Source, detect

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_FILES = 5000
MAX_TOTAL_BYTES = 50 * 1024 * 1024
SKIP_DIRS = {"node_modules", "__pycache__", "venv", ".venv", "dist", "build", "vendor",
             "site-packages", "target"}


class IngestError(ValueError):
    pass


@dataclass
class Ingested:
    graph: Graph
    refs: list[RawRef] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)


def _walk(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS)
        for f in sorted(filenames):
            if f.startswith("."):
                continue
            p = Path(dirpath) / f
            if not p.is_symlink():
                out.append(p)
    return out


def _rel(path: Path, root: Path) -> str:
    base = root if root.is_dir() else root.parent
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.name


def ingest(paths: list[str | Path], ctx: Context | None = None,
           project: str = "") -> Ingested:
    ctx = ctx or Context()
    graph = Graph()
    result = Ingested(graph)
    plan: list[tuple[int, str, Path, Source, str]] = []
    total = 0
    count = 0
    for raw in paths:
        root = Path(raw)
        if not root.exists():
            raise IngestError(f"no such file or folder: {raw}")
        for path in _walk(root):
            count += 1
            if count > MAX_FILES:
                raise IngestError(f"too many files (limit {MAX_FILES}); point at a smaller folder")
            rel = _rel(path, root)
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                result.skipped.append((rel, "larger than 2 MiB"))
                continue
            total += size
            if total > MAX_TOTAL_BYTES:
                raise IngestError("inputs larger than 50 MiB in total")
            try:
                text = path.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
            except OSError as exc:
                result.skipped.append((rel, f"unreadable: {exc.strerror}"))
                continue
            src = detect(rel, text[:8192])
            if src is None:
                continue
            plan.append((src.priority, rel, path, src, text))
    for _prio, rel, _path, src, text in sorted(plan, key=lambda p: (p[0], p[1])):
        nodes, refs = src.parse(ctx, rel, text)
        for n in nodes:
            graph.add_node(n)
        result.refs.extend(refs)
        graph.sources.append(SourceFile(rel, src.name, len(nodes)))
    graph.sources.sort(key=lambda s: s.path)
    graph.meta["project"] = project or infer_project(graph)
    return result


def infer_project(graph: Graph) -> str:
    """The title of the document that defines requirements, without a 'PRD:' prefix."""
    for n in graph.by_kind(REQUIREMENT):
        doc = str(n.attrs.get("doc", "")).strip()
        if doc:
            return re.sub(r"^(?:PRD|Spec|Requirements|BRD|SRS)\s*[:–-]\s*", "", doc,
                          flags=re.I).strip()
    return "this project"
