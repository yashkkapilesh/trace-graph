"""GitHub exports as JSON: pull requests, issues, commits and releases.

Accepts what ``gh`` prints, for example::

    gh api repos/OWNER/REPO/pulls?state=all --paginate > pulls.json
    gh pr list --state all --json number,title,body,url,mergedAt,headRefName > pulls.json
    gh api repos/OWNER/REPO/issues?state=all --paginate > issues.json
    gh api repos/OWNER/REPO/commits --paginate > commits.json
    gh api repos/OWNER/REPO/releases > releases.json

or one object with ``pulls`` / ``issues`` / ``commits`` / ``releases`` arrays.
"""

from __future__ import annotations

import json
from typing import Any

from ..ids import find_refs, normalize_version
from ..models import PR, RELEASE, TICKET, Node, RawRef
from . import Context, Parsed, Source

MAX_ITEMS = 20000


def detect(rel: str, head: str) -> bool:
    if not rel.lower().endswith(".json"):
        return False
    h = head.lstrip()[:4000]
    return h.startswith(("[", "{")) and any(k in h for k in (
        '"number"', '"sha"', '"tag_name"', '"pulls"', '"commits"', '"releases"', '"issues"'))


def _items(data: Any) -> list[tuple[str, dict[str, Any]]]:
    out: list[tuple[str, dict[str, Any]]] = []
    if isinstance(data, dict):
        for key in ("pulls", "pull_requests", "issues", "commits", "releases"):
            for item in data.get(key, []) or []:
                if isinstance(item, dict):
                    out.append((key, item))
        return out
    if isinstance(data, list):
        return [("", item) for item in data if isinstance(item, dict)]
    return out


def parse(ctx: Context, rel: str, text: str) -> Parsed:
    try:
        data = json.loads(text)
    except ValueError:
        return [], []
    nodes: list[Node] = []
    refs: list[RawRef] = []
    for idx, (hint, item) in enumerate(_items(data)[:MAX_ITEMS]):
        where = f"{rel}:{idx + 1}"
        if "tag_name" in item or hint == "releases":
            vid = normalize_version(str(item.get("tag_name") or item.get("name") or ""))
            if not vid:
                continue
            date = str(item.get("published_at") or item.get("created_at") or "")[:10]
            body = ctx.clean(str(item.get("body") or ""))
            nodes.append(Node(vid, RELEASE, f"{vid} ({date})" if date else vid, body, where,
                              url=str(item.get("html_url") or ""),
                              attrs={"date": date} if date else {}))
            refs += [r for r in find_refs(vid, body, where) if r.kind != "version"]
            continue
        if ("sha" in item and isinstance(item.get("commit"), dict)) or hint == "commits":
            # Commits are linked by the git log parser rules: squash "(#45)" aliases the PR.
            from .gitlog import commit_nodes
            msg = str((item.get("commit") or {}).get("message") or item.get("message") or "")
            n, r = commit_nodes(ctx, str(item.get("sha") or ""), msg, where,
                                str(item.get("html_url") or ""))
            nodes += n
            refs += r
            continue
        if "number" not in item:
            continue
        try:
            num = int(item["number"])
        except (TypeError, ValueError):
            continue
        is_pr = hint in ("pulls", "pull_requests") or any(
            k in item for k in ("pull_request", "merged_at", "mergedAt", "head", "headRefName",
                                "merge_commit_sha", "isDraft"))
        title = ctx.clean(str(item.get("title") or ""))
        body = ctx.clean(str(item.get("body") or ""))
        branch = ""
        if isinstance(item.get("head"), dict):
            branch = str(item["head"].get("ref") or "")
        branch = branch or str(item.get("headRefName") or "")
        state = str(item.get("state") or "")
        merged = str(item.get("merged_at") or item.get("mergedAt") or "")
        attrs: dict[str, Any] = {"state": "merged" if merged else state.lower()}
        if merged:
            attrs["merged"] = merged[:10]
        if branch:
            attrs["branch"] = branch
        nid = f"#{num}"
        node = Node(nid, PR if is_pr else TICKET, title or nid, f"{title}\n{body}".strip(),
                    where, url=str(item.get("html_url") or item.get("url") or ""), attrs=attrs)
        nodes.append(node)
        refs += [r for r in find_refs(nid, f"{title}\n{branch}\n{body}", where)
                 if r.target != nid and r.kind != "version"]
        milestone = item.get("milestone")
        if isinstance(milestone, dict) and normalize_version(str(milestone.get("title") or "")):
            refs.append(RawRef(nid, normalize_version(str(milestone["title"])), "version", True,
                               where))
    return nodes, refs


SOURCE = Source("github", 10, detect, parse)
