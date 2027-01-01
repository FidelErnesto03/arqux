"""Shared evidence for human/agent deliberation over actual governance sources.

Reviews are advisory and separate from canonical handlers. No client sends
a filesystem path to the portal. Never use a proposal as execution authority.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .concurrency import reentrant_file_lock
from .cortex.atomic import atomic_write_text
from .state import find_project_root, find_workspace_root, list_registered_projects

GROUPS = {
    "identities": "behavioral",
    "skills": "operational",
    "templates": "operational",
    "cycles": "operational",
    "blueprints": "operational",
    "tasks": "operational",
    "policies": "institutional",
    "directives": "institutional",
    "context": "contextual",
    "contexts": "contextual",
    "issues": "contextual",
    "loops": "operational",
    "reports": "evidence",
    "handoffs": "evidence",
    "timelog": "evidence",
    "evidence": "evidence",
    "originals": "evidence",
    "sessions": "evidence",
    "decisions": "contextual",
    "contracts": "institutional",
    "standards": "institutional",
    "rules": "institutional",
    "guidelines": "institutional",
    "guides": "operational",
    "governance": "institutional",
    "procedures": "operational",
    "knowledge": "contextual",
    "manifests": "institutional",
    "assignments": "operational",
    "agents": "behavioral",
}
ROOTS = {
    "brain.cortex",
    "meta-brain.cortex",
    "projects.cortex",
    "context.cortex",
    "learn-policies.cortex",
    "manifest.md",
    "manifest.cortex",
    "brain.md",
    "meta-brain.md",
    "policy.cortex",
    "directives.cortex",
    "governance.cortex",
    "governance.md",
    "rules.cortex",
    "axioms.cortex",
    "guides.cortex",
    "rules.md",
    "directives.md",
    "policy.md",
    "standards.md",
    "contracts.cortex",
    "knowledge.cortex",
    "agents.md",
}
GUIDES = {"AGENTS.md", "AGENTS.lite.md", "AGENTS.full.md", "CLAUDE.md", "GEMINI.md"}
SKIP = {
    "archive",
    "vault",
    "secrets",
    "credentials",
    "backups",
    ".git",
    "private",
    "behavior-pending",
    "behavior-audit",
    "reviews",
    "keys",
    "logs",
    "cache",
    "node_modules",
}
SENSITIVE = re.compile(
    r"(?i)\b(?:password|passphrase|credential|secret|secreto|token|api[_ -]?key|authorization|contraseña|private[_ -]?key)\b|-----BEGIN |\b(?:sk-|gh[pousr]_|xox[baprs]-)\w{8}|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}"
)
ROW = re.compile(r"^([A-Z][A-Z0-9_]{1,14}):([\w.\-]+)\s*\{")
ID = re.compile(r"^[a-f0-9]{20}$")
LIMIT = 512 * 1024
FIELDS = ("observation", "proposal", "when", "exception")
FINAL = {"dismissed", "withdrawn", "evaluated"}
ROUTES = {
    "behavioral": "identity.get → identity.record",
    "contextual": "project.lessons → identity.record (project)",
    "operational": "governance.protocol → handler.how_to",
    "institutional": "governance.preflight → Architect",
    "evidence": "evidence.record",
}


class ReviewError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise ReviewError(code)


def digest(text):
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()


def plain(text, n=400, required=False):
    require(isinstance(text, str), "INVALID_TEXT")
    text = text.strip()
    require((text or not required) and len(text) <= n and text.isprintable(), "INVALID_TEXT")
    require(not SENSITIVE.search(text), "PRIVATE_CONTENT")
    return text


def local_root(start):
    where = Path(start or ".").resolve()
    root = find_project_root(start=where) or find_workspace_root(start=where)
    require(root and root.is_dir() and not root.is_symlink(), "NO_GOVERNANCE")
    return root


def scopes(start):
    """Current project, enclosing workspace and local registered projects."""
    here = local_root(start)
    ws = find_workspace_root(start=here.parent)
    result = {"current": here}
    if not ws or ws.is_symlink():
        return result
    if ws != here:
        result["workspace"] = ws
        return result
    if (ws / "meta-brain.cortex").is_symlink():
        return result
    for item in list_registered_projects(ws):
        p = Path(item["path"])
        if not p.is_absolute() or p.is_symlink():
            continue
        candidate = p.resolve() / ".arqux"
        if (
            candidate.is_relative_to(ws.parent)
            and candidate != ws
            and not candidate.is_symlink()
            and (candidate / "brain.cortex").is_file()
            and not (candidate / "brain.cortex").is_symlink()
            and not candidate.is_relative_to(ws)
        ):
            result["p-" + digest(candidate.relative_to(ws.parent).as_posix())[:16]] = candidate
    return result


def sources(root):
    for name in sorted(GUIDES):
        p = root.parent / name
        if p.is_file() and not p.is_symlink():
            yield name, p, "institutional"
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(
            n
            for n in dirs
            if n.lower() not in SKIP
            and not n.startswith(".")
            and not (base / n).is_symlink()
            and (base != root or n in GROUPS)
        )
        for name in sorted(files):
            path = base / name
            if path.is_symlink() or not path.is_file() or ".bak" in name or name.startswith("."):
                continue
            rel = path.relative_to(root)
            if base == root and name.lower() not in ROOTS:
                continue
            if not name.lower().endswith(
                (".cortex", ".md", ".yaml", ".yml", ".cortex.tmpl", ".md.tmpl")
            ):
                continue
            if any(SENSITIVE.search(x) or not x.isprintable() for x in rel.parts):
                continue
            layer = GROUPS.get(rel.parts[0], "contextual")
            if name in (
                "learn-policies.cortex",
                "policy.cortex",
                "directives.cortex",
                "axioms.cortex",
                "guides.cortex",
                "rules.md",
                "directives.md",
                "policy.md",
                "standards.md",
                "contracts.cortex",
                "knowledge.cortex",
                "agents.md",
                "governance.cortex",
                "governance.md",
            ):
                layer = "institutional"
            yield ".arqux/" + rel.as_posix(), path, layer


def route(rel, layer, tag):
    if rel.startswith(".arqux/identities/"):
        if tag in ("AXM", "LIM"):
            return "identity.get → identity.elevate"
        return ROUTES["behavioral"]
    if layer == "evidence":
        return ROUTES[layer]
    if tag in ("AXM", "LIM", "POL", "DIR") or layer == "institutional":
        return ROUTES["institutional"]
    if "/blueprints/" in rel:
        return "governance.protocol (blueprint)"
    if "/tasks/" in rel:
        return "governance.protocol (task)"
    if "/skills/" in rel:
        return "skill.edit"
    if "/templates/" in rel:
        return "template.get → template.refresh"
    if "/loops/" in rel:
        return "governance.protocol (loop)"
    if "/issues/" in rel:
        return "governance.protocol (issue)"
    if "/cycles/" in rel:
        return "governance.protocol (cycle)"
    if rel == ".arqux/brain.cortex" and tag == "LNG":
        return ROUTES["contextual"]
    return "governance.preflight → handler.how_to"


def points(text, rel, layer):
    counts = Counter()
    section = ""
    lines = text.splitlines()
    cortex = any(v.strip() == "$0" for v in lines[:10])
    for i, line in enumerate(lines):
        line = line.strip()
        if line.startswith("$"):
            section = line.split(":", 1)[0]
        found = ROW.match(line)
        tag = ""
        excerpt = ""
        if found:
            tag, key = found.groups()
            if key.endswith("_contract") or tag in {
                "SEC",
                "PWD",
                "KEY",
                "TKN",
                "VLT",
                "AUTH",
                "CRED",
            }:
                continue
            title = tag + ":" + key
            attr = re.search(
                r'\b(?:body|lesson|description|summary|title|purpose|value|text|decision|reason):\s*"((?:[^"\\]|\\.)*)"',
                line,
            )
            if attr:
                excerpt = attr.group(1)
            elif line.endswith("{") and i + 1 < len(lines):
                excerpt = lines[i + 1].strip()
            elif ":" not in line.partition("{")[2]:
                excerpt = line.partition("{")[2].rstrip("}")
        elif line.startswith("$") and re.match(r"^\$[1-9]\d*:", line):
            title = line[:96]
        elif (
            not cortex
            and rel.lower().endswith(".md")
            and re.match(r"^#{1,5}\s+\S", line)
            and not line.startswith(("# $", "# --", "# Sigil"))
        ):
            title = line.lstrip("# ")[:96]
            excerpt = next((x.strip() for x in lines[i + 1 : i + 5] if x.strip()), "")
        else:
            continue
        block = line
        if found and line.endswith("{"):
            more = []
            for part in lines[i + 1 : i + 101]:
                if part.startswith("$") or ROW.match(part):
                    break
                more.append(part)
                if part.strip() == "}":
                    break
            block += "\n" + "\n".join(more)
        elif not found:
            more = []
            for part in lines[i + 1 :]:
                if part.startswith("$") or (not cortex and part.startswith("#")):
                    break
                more.append(part)
            block += "\n" + "\n".join(more)
        if SENSITIVE.search(title) or not title.isprintable():
            continue
        if SENSITIVE.search(excerpt) or not excerpt.isprintable() or layer == "evidence":
            excerpt = ""
        key = section + "|" + title
        counts[key] += 1
        entry_layer = "institutional" if tag in ("AXM", "LIM", "POL", "DIR") else layer
        yield {
            "id": digest(key + "|" + str(counts[key]))[:20],
            "title": title,
            "line": i + 1,
            "layer": entry_layer,
            "excerpt": excerpt[:320],
            "route": route(rel, layer, tag),
            "fingerprint": digest(block),
        }


def read_source(root, rel, path, layer):
    require(path.is_file() and not path.is_symlink() and path.resolve() == path, "SOURCE_MISSING")
    require(path.stat().st_size <= LIMIT, "SOURCE_TOO_LARGE")
    raw = path.read_bytes()
    require(len(raw) <= LIMIT, "SOURCE_TOO_LARGE")
    text = raw.decode("utf-8-sig")
    data = {
        "file": rel,
        "revision": digest(raw),
        "size": len(raw),
        "layer": layer,
        "route": route(rel, layer, ""),
    }
    rows = list(points(text, rel, layer))
    data["points"] = rows
    data["integrity"] = "untracked"
    if text.startswith("# $INTEGRITY:"):
        from .security import seal_cortex_text

        normalized = text.replace("\r\n", "\n")
        data["integrity"] = "sealed" if seal_cortex_text(normalized) == normalized else "mismatch"
    if (
        (root / "integrity.cortex").is_file()
        and not (root / "integrity.cortex").is_symlink()
        and path.parent != root.parent
    ):
        from .integrity import read_provenance

        source = read_provenance(path)
        if source:
            data["registered_revision"] = source.get("revision")
            if source.get("sha256") != data["revision"]:
                data["integrity"] = "mismatch"
            elif data["integrity"] != "mismatch":
                data["integrity"] = "registered"
    return data


def lookup(root, file, point=""):
    for rel, path, layer in sources(root):
        if rel == file:
            data = read_source(root, rel, path, layer)
            if point:
                selected = next((p for p in data["points"] if p["id"] == point), None)
                require(selected, "POINT_MISSING")
                data.update(selected)
            data.pop("points")
            return data
    raise ReviewError("SOURCE_MISSING")


def _dir(root):
    folder = root / "reviews"
    require(not folder.is_symlink(), "UNSAFE_DIRECTORY")
    return folder


def _read(path):
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size < 131072, "INVALID_REVIEW"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    require(
        isinstance(data, dict) and data.get("id") == path.stem and data.get("history"),
        "INVALID_REVIEW",
    )
    require(
        digest(json.dumps({k: v for k, v in data.items() if k != "etag"}, sort_keys=True))
        == data.get("etag"),
        "INVALID_REVIEW",
    )
    return data


def reviews(root):
    for p in _dir(root).glob("*.json"):
        if ID.fullmatch(p.stem):
            try:
                yield _read(p)
            except (OSError, ValueError, TypeError):
                yield {"id": p.stem, "state": "unreadable"}


def reminder(root):
    """Small signal for resumption, never inject proposal text into a prompt."""
    try:
        counts = Counter(x["state"] for x in reviews(root) if x["state"] not in FINAL)
    except (OSError, ValueError):
        return {"review_warning": "CHECK_REVIEWS"}
    return (
        {"review_counts": dict(counts), "review_lookup": "governance.protocol(action=reviews)"}
        if counts
        else {}
    )


def _current(root, case):
    try:
        data = lookup(root, case["file"], case.get("point", ""))
        expected = case.get("applied_revision", case["revision"])
        return {
            "current": data["revision"],
            "current_excerpt": data.get("excerpt", ""),
            "drift": data["revision"] != expected,
            "integrity": data["integrity"],
            "point_changed": data.get("fingerprint", data["revision"]) != case["fingerprint"],
        }
    except (OSError, ValueError):
        return {"current": "", "drift": True, "integrity": "missing", "point_changed": False}


def recommend(case):
    if case["state"] in FINAL:
        return "closed"
    if case["integrity"] in ("missing", "mismatch"):
        return "check_source"
    if case["state"] == "returned":
        return "reformulate"
    if case["state"] == "agreed" and case["drift"] and case["point_changed"]:
        return "compare_change"
    if case["drift"]:
        return "recheck_revision"
    return {"verified": "observe_outcome", "agreed": "use_governed_route"}.get(
        case["state"], "review_together"
    )


def explore(
    start,
    action="explore",
    scope="current",
    file="",
    query="",
    offset=0,
    limit=30,
    layer="",
    case_id="",
):
    options = scopes(start)
    require(isinstance(scope, str) and scope in options, "UNKNOWN_SCOPE")
    require(
        type(limit) is int and 1 <= limit <= 80 and type(offset) is int and offset >= 0,
        "INVALID_PAGE",
    )
    root = options[scope]
    require(
        all(isinstance(x, str) for x in (file, query, layer, case_id)) and len(query) <= 200,
        "INVALID_QUERY",
    )
    output = {
        "scope": scope,
        "scopes": [
            {"id": key, "name": v.parent.name, "workspace": (v / "meta-brain.cortex").is_file()}
            for key, v in options.items()
        ],
    }
    if action == "reviews":
        values = sorted(reviews(root), key=lambda x: x.get("updated", ""), reverse=True)
        output["states"] = dict(Counter(c["state"] for c in values))
        rows = []
        eligible = [
            c
            for c in values
            if (not case_id or c["id"] == case_id)
            and (not file or c.get("file") == file)
            and (not layer or c["state"] == layer)
        ]
        for case in eligible[offset : offset + limit]:
            if case["state"] != "unreadable":
                case.update(_current(root, case))
                case["next_step"] = recommend(case)
                if not case_id:
                    case["history"] = case["history"][-1:]
            rows.append(case)
        return dict(output, items=rows, total=len(eligible), offset=offset)
    require(action == "explore", "INVALID_ACTION")
    matches = []
    terms = query.casefold().split()
    issues = []
    counts = Counter()
    source = None
    for rel, path, kind in sources(root):
        if file and rel != file:
            continue
        try:
            data = read_source(root, rel, path, kind)
        except (OSError, ValueError):
            issues.append(rel)
            continue
        rows = data.pop("points")
        counts[kind] += 1
        if file:
            source = data
        if layer or terms or file:
            for item in rows:
                if layer and layer != item["layer"]:
                    continue
                hay = (rel + " " + item["title"] + " " + item["excerpt"]).casefold()
                if all(t in hay for t in terms):
                    matches.append(dict(data, **item) if not file else item)
        else:
            matches.append(dict(data, count=len(rows)))
    if file:
        require(source, "SOURCE_UNAVAILABLE")
        if file.startswith(".arqux/identities/") and source["integrity"] != "mismatch":
            from .handlers.identity.behavior import entries
            from .handlers.identity.reflection import evidence

            ident = Path(file).stem
            try:
                text = (root / "identities" / Path(file).name).read_text(encoding="utf8")
                source["learning"] = evidence(root, ident, entries(text))
            except (OSError, ValueError, TypeError):
                source["learning_unavailable"] = True
    return dict(
        output,
        items=matches[offset : offset + limit],
        total=len(matches),
        offset=offset,
        counts=dict(counts),
        unavailable=issues[:10],
        unavailable_total=len(issues),
        source=source,
        **reminder(root),
    )


def change(start, scope, request, ctx, *, portal=False):
    """A review is not a source edit, an approval capability or an instruction."""
    options = scopes(start)
    require(isinstance(scope, str) and scope in options, "UNKNOWN_SCOPE")
    root = options[scope]
    require(isinstance(request, dict) and request, "INVALID_REVIEW")
    ctx.check("governance.protocol", review=request, action="review")
    actor = plain(ctx.effective_agent, 100, True)
    op = request.get("op")
    require(
        op in ("propose", "amend", "withdraw", "return", "agree", "dismiss", "verify", "assess"),
        "INVALID_OPERATION",
    )
    if not portal and op == "propose":
        require(request.get("share") is True, "EXPLICIT_SHARING_REQUIRED")
    if op not in ("propose", "amend", "withdraw"):
        require(portal and request.get("confirm") is True, "PORTAL_CONFIRMATION_REQUIRED")
    require(not portal or request.get("confirm") is True, "CONFIRM_REQUIRED")
    allowed = {"op", "confirm"} if portal else {"op"}
    if op == "propose":
        allowed.update(("file", "point", "revision", *FIELDS))
        if not portal:
            allowed.add("share")
    else:
        allowed.update(("id", "etag", "comment"))
        if op == "amend":
            allowed.update((*FIELDS, "revision"))
        if op in ("verify", "assess"):
            allowed.add("current")
        if op == "assess":
            allowed.add("outcome")
    require(not set(request) - allowed, "UNKNOWN_FIELD")
    case_id = secrets.token_hex(10) if op == "propose" else request.get("id")
    require(isinstance(case_id, str) and ID.fullmatch(case_id), "INVALID_ID")
    folder = _dir(root)
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / (case_id + ".json")
    lock = folder / "review.lock"
    require(
        not lock.is_symlink()
        and not path.is_symlink()
        and not path.with_suffix(".json.lock").is_symlink(),
        "UNSAFE_PATH",
    )
    with reentrant_file_lock(lock):
        channel = "portal" if portal else "agent"
        if op == "propose":
            require(not path.exists(), "ALREADY_EXISTS")
            rel = request.get("file")
            point = request.get("point", "")
            require(isinstance(rel, str) and isinstance(point, str), "INVALID_TARGET")
            case = {
                "id": case_id,
                "file": rel,
                "point": point,
                "author": actor,
                "channel": channel,
                "history": [],
            }
        else:
            case = _read(path)
            require(case["etag"] == request.get("etag"), "STALE_REVIEW")
            require(case["state"] not in FINAL, "REVIEW_CLOSED")
        state = case.get("state", "")
        comment = plain(request.get("comment", ""), 600, op not in ("propose", "withdraw"))
        event = {
            "op": op,
            "actor": actor,
            "channel": channel,
            "comment": comment,
            "at": datetime.now(timezone.utc).isoformat(),
        }
        if op in ("propose", "amend"):
            if op == "amend":
                require(
                    state == "returned"
                    and (portal or (case["channel"] == "agent" and actor == case["author"])),
                    "NOT_AUTHOR",
                )
            current = lookup(root, case["file"], case["point"])
            require(current["revision"] == request.get("revision"), "STALE_SOURCE")
            payload = {
                k: plain(request.get(k, ""), 600, k in ("observation", "proposal")) for k in FIELDS
            }
            case.update(
                payload,
                revision=current["revision"],
                route=current["route"],
                layer=current["layer"],
                title=current.get("title", ""),
                before=current.get("excerpt", ""),
                fingerprint=current.get("fingerprint", current["revision"]),
                state="open",
            )
            event.update(payload, revision=case["revision"])
            if op == "propose":
                for previous in reviews(root):
                    if (
                        previous.get("file") == case["file"]
                        and previous.get("point") == case["point"]
                        and previous.get("state") not in FINAL
                        and previous.get("proposal") == case["proposal"]
                    ):
                        raise ReviewError("DUPLICATE_REVIEW")
        elif op == "withdraw":
            require(
                state in ("open", "returned")
                and actor == case["author"]
                and case["channel"] == channel,
                "NOT_AUTHOR",
            )
            case["state"] = "withdrawn"
        elif op == "dismiss":
            case["state"] = "dismissed"
        elif op == "return":
            require(state in ("open", "agreed", "verified"), "INVALID_STATE")
            case.pop("applied_revision", None)
            case["state"] = "returned"
        else:
            current = _current(root, case)
            require(current["current"] and current["integrity"] != "mismatch", "CHECK_INTEGRITY")
            if op == "agree":
                require(state == "open" and not current["drift"], "STALE_SOURCE")
                case["state"] = "agreed"
            elif op == "verify":
                require(
                    state == "agreed"
                    and current["point_changed"]
                    and current["drift"]
                    and request.get("current") == current["current"],
                    "CHANGE_NOT_OBSERVED",
                )
                case.update(state="verified", applied_revision=current["current"])
                event["revision"] = current["current"]
            else:
                require(
                    state == "verified"
                    and not current["drift"]
                    and request.get("current") == current["current"],
                    "STALE_SOURCE",
                )
                require(
                    request.get("outcome") in ("helped", "mixed", "contradicted"), "INVALID_OUTCOME"
                )
                case.update(state="evaluated", outcome=request["outcome"])
                event["outcome"] = case["outcome"]
        case["updated"] = event["at"]
        case["history"].append(event)
        case.pop("etag", None)
        case["etag"] = digest(json.dumps(case, sort_keys=True))
        text = json.dumps(case, ensure_ascii=False, sort_keys=True)
        require(len(text.encode()) < (125000 if case["state"] in FINAL else 117000), "REVIEW_FULL")
        from .core.policy_engine import evaluate_write_hooks

        require(
            not evaluate_write_hooks(path, "governance.protocol", text, when="pre"), "POLICY_DENIED"
        )
        atomic_write_text(text, str(path), keep_backup=False)
        require(_read(path) == case, "REVIEW_VERIFY_FAILED")
    return {
        "id": case_id,
        "state": case["state"],
        "etag": case["etag"],
        "source_written": False,
        "route": case["route"],
    }
