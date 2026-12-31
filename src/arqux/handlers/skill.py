"""`skill` module — skill management under Arqux governance.

Handlers:
    skill.import  — acquire a skill from external source, store original in originals/
    skill.convert — convert skill from native format to CORTEX ultra-dense
    skill.record  — record a deviation (ADA) in the skill file's $0: ADAPTATIONS section
    skill.evolve  — apply an approved adaptation, updating the skill
    skill.list    — list all available skills in .arqux/skills/

Adaptations are stored INSIDE the skill file as section $0: ADAPTATIONS (before $1).
Each ADA entry documents a deviation between what the skill says and what was actually done.
When evolve is approved, the adaptation moves from $0 into the relevant section
and $0 is updated accordingly.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from ..cortex_out import CortexOUT
from ..newlines import write_text_lf
from ..permissions import PermissionContext
from ..state import cortex_write, crud_add, find_workspace_root, find_write_project_root
from ..sync import sync_brain

SKILL_DIR = "skills"
ORIGINALS_DIR = "skills/originals"


def _resolve_arqux_root(path: str | None = None, scope: str | None = None) -> Path | None:
    """Find the .arqux/ root from path (workspace or project).

    ``scope='project'`` and ``scope='workspace'`` force one level. Without
    ``scope`` the deepest container that owns *path* wins: a path inside a
    project edits the project copy; a path at the workspace root edits the
    workspace copy. The old workspace-first order made project-level skills
    unreachable from inside a project.
    """
    start = Path(path or os.getcwd()).resolve()
    ws = find_workspace_root(start=path)
    pr = find_write_project_root(start=path)

    if scope == "workspace":
        return ws
    if scope == "project":
        return pr
    if pr is not None and start.is_relative_to(pr.parent):
        return pr
    if ws is not None:
        return ws
    return pr


def _skill_path(arqux: Path, name: str) -> Path:
    """Return the path to a skill file in .arqux/skills/."""
    return arqux / SKILL_DIR / f"{name}.skill.md"


def _candidate_arqux_roots(path: str | None = None, scope: str | None = None) -> list[Path]:
    """Ordered `.arqux` roots for skill resolution (project before workspace).

    A project without its own `.arqux/skills/` still sees the workspace skills;
    same-name project skills override workspace ones. Explicit scope narrows to
    one layer.
    """
    start = Path(path or os.getcwd()).resolve()
    ws = find_workspace_root(start=path)
    pr = find_write_project_root(start=path)
    roots: list[Path] = []

    def _push(p: Path | None) -> None:
        if p is None:
            return
        rp = p.resolve()
        if rp not in roots:
            roots.append(rp)

    if scope == "workspace":
        _push(ws)
        return roots
    if scope == "project":
        _push(pr)
        return roots
    if pr is not None and start.is_relative_to(pr.parent):
        _push(pr)
        _push(ws)
    else:
        _push(ws)
        _push(pr)
    return roots


# BLP-012 — universal skill resolver (D).
_SUFFIXES = (".skill.md", ".md", "")


def _available_skill_names(arqux: Path, limit: int = 20) -> list[str]:
    """List skill files (relative paths, originals/ excluded) for guidance."""
    skills_dir = arqux / SKILL_DIR
    if not skills_dir.is_dir():
        return []
    names: list[str] = []
    for f in sorted(skills_dir.rglob("*")):
        if f.is_file() and ORIGINALS_DIR.split("/")[0] + "/originals" not in str(
            f.relative_to(arqux)
        ):
            names.append(str(f.relative_to(skills_dir)))
        if len(names) >= limit:
            break
    return names


def resolve_skill(arqux: Path, name: str) -> dict[str, Any]:
    """Resolve a skill name to a file under ``.arqux/skills/`` (BLP-012).

    Resolution order (root exact match always wins — backward compatible):

    1. Root exact: ``<name>.skill.md``, ``<name>.md``, ``<name>``.
    2. Explicit relative path: ``<subdir>/<name>`` (with/without suffix).
    3. Recursive unique match anywhere under ``skills/``.

    Ambiguity → ``AMBIGUOUS`` with candidates; nothing found →
    ``NOT_FOUND`` with available skills. Traversal (``..``, absolute)
    → ``INVALID_ARGS``. Returns a dict with keys:
    ``ok`` (bool), ``path`` (Path|None), ``code``, ``candidates``,
    ``available_skills``.
    """
    base: dict[str, Any] = {
        "ok": False, "path": None, "code": None,
        "candidates": [], "available_skills": [],
    }
    if not name or ".." in name or Path(name).is_absolute() or "\\" in name:
        base["code"] = "INVALID_ARGS"
        return base

    skills_dir = arqux / SKILL_DIR

    # originals/ holds raw canon — never a resolvable skill.
    if name.split("/", 1)[0] == ORIGINALS_DIR.split("/")[-1]:
        base.update(code="NOT_FOUND", available_skills=_available_skill_names(arqux))
        return base

    # 1. Root exact (previous behavior has absolute priority).
    for suffix in _SUFFIXES:
        candidate = skills_dir / f"{name}{suffix}"
        if candidate.is_file() and candidate.parent == skills_dir:
            base.update(ok=True, path=candidate)
            return base

    # 2. Explicit relative path.
    if "/" in name:
        for suffix in _SUFFIXES:
            candidate = skills_dir / f"{name}{suffix}"
            if candidate.is_file():
                base.update(ok=True, path=candidate)
                return base
        base.update(
            code="NOT_FOUND",
            available_skills=_available_skill_names(arqux),
        )
        return base

    # 3. Recursive unique match.
    if skills_dir.is_dir():
        originals = (arqux / ORIGINALS_DIR).resolve()
        found: list[Path] = []
        for suffix in (".skill.md", ".md"):
            found.extend(
                p for p in skills_dir.rglob(f"**/{name}{suffix}")
                if p.is_file() and originals not in p.resolve().parents
            )
        found.extend(
            p for p in skills_dir.rglob(f"**/{name}")
            if p.is_file() and originals not in p.resolve().parents
        )
        # Deduplicate while preserving order.
        seen: set[str] = set()
        unique = [p for p in found if not (str(p) in seen or seen.add(str(p)))]
        if len(unique) == 1:
            base.update(ok=True, path=unique[0])
            return base
        if len(unique) > 1:
            base.update(
                code="AMBIGUOUS",
                candidates=[str(p.relative_to(skills_dir)) for p in unique],
            )
            return base

    base.update(code="NOT_FOUND", available_skills=_available_skill_names(arqux))
    return base


_ADAPTATIONS_SECTION_RE = re.compile(r"^\$\d+:\s*ADAPTATIONS\s*$", re.MULTILINE)


def _adaptations_span(content: str) -> tuple[int, int] | None:
    """Return (start, end) offsets of the ``$N: ADAPTATIONS`` section.

    ``start`` is the offset right after the section header line; ``end`` the
    start of the next ``$N:`` header (or EOF). ``None`` when absent.
    """
    header = _ADAPTATIONS_SECTION_RE.search(content)
    if header is None:
        return None
    body_start = content.index("\n", header.start()) + 1
    nxt = re.search(r"^\$\d+:", content[body_start:], re.MULTILINE)
    body_end = body_start + nxt.start() + 1 if nxt else len(content)
    return body_start, body_end


def _append_ada_to_skill(skill_path: Path, name: str, line: str) -> None:
    """Append an ADA entry to the skill file's ``$N: ADAPTATIONS`` section.

    ADAs are operational entries — the codec forbids them in ``$0``
    (E033), so they live in their own numbered section. If absent, the
    section is appended at the end of the file.
    """
    content = skill_path.read_text(encoding="utf-8")
    ada_entry = f"ADA:{name}{{{line}}}\n"

    span = _adaptations_span(content)
    if span is not None:
        body_start, body_end = span
        content = content[:body_end] + ada_entry + content[body_end:]
    else:
        content = content.rstrip("\n") + f"\n\n$4: ADAPTATIONS\n\n{ada_entry}\n"

    write_text_lf(skill_path, content)
    from ..integrity import record_governance_write

    record_governance_write(skill_path)


# ---------------------------------------------------------------------------
# skill.import
# ---------------------------------------------------------------------------


def import_skill(
    source: str,
    name: str,
    content: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Acquire a skill from an external source.

    Stores the original (canon) in ``.arqux/skills/originals/``.
    The skill is NOT yet usable — ``skill.convert`` must be called next.

    BLP-009: ``content`` accepts a CORTEX entry string with keys
    ``source, name, body``. When the content parses as CORTEX and
    contains a ``body`` key, the parsed values override the individual
    ``source``, ``name`` params, and ``body`` becomes the actual content
    to write. Otherwise content is treated as raw text (retrocompatible).
    """
    arqux = _resolve_arqux_root(path)
    if arqux is None:
        return CortexOUT.error("no arqux root found (workspace or project)", code="NOT_FOUND")

    originals_dir = arqux / ORIGINALS_DIR
    originals_dir.mkdir(parents=True, exist_ok=True)

    # BLP-009: try to parse content as CORTEX. If it yields a 'body'
    # key, treat it as the CORTEX content form. Otherwise, treat as
    # raw text (retrocompatibility).
    raw_body: str | None = None
    content_ignored: list[str] = []
    if content:
        from ..cortex.parse_content import parse_content_entry, unused_content_keys
        parsed = parse_content_entry(content)
        if parsed and "body" in parsed:
            # CORTEX form — extract fields.
            source = parsed.get("source", source)
            name = parsed.get("name", name)
            raw_body = parsed["body"]
            content_ignored = unused_content_keys(
                parsed, {"source", "name", "body"}, raw=content,
            )
        else:
            raw_body = content

    from ..constants import PROTECTED_SKILLS

    if name in PROTECTED_SKILLS:
        return CortexOUT.error(
            f"skill {name!r} is a protected native skill and cannot be imported",
            code="PROTECTED_SKILL",
        )

    skill_filename = f"{name}.skill.md"
    dest = originals_dir / skill_filename

    if not raw_body:
        return CortexOUT.work(
            f"skill.import ready name={name} source={source}",
            name=name,
            source=source,
            status="awaiting_content",
            instruction=f"Provide the raw content of {name}.skill.md from {source}. "
                        f"Once provided, call skill.import again with content=<raw_text>.",
        )

    if dest.exists():
        return CortexOUT.error(
            f"skill {name!r} already exists in originals/",
            code="ALREADY_EXISTS",
        )

    write_text_lf(dest, raw_body)
    from ..integrity import record_governance_write

    record_governance_write(dest)
    fields: dict[str, Any] = {
        "name": name,
        "source": source,
        "storage": str(dest),
        "status": "imported",
        "next_step": f"Call skill.convert(name={name!r}) to convert to CORTEX ultra-dense format.",
    }
    if content_ignored:
        fields["content_ignored"] = content_ignored
    return CortexOUT.work(
        f"skill.import ok name={name} source={source} size={len(raw_body)}",
        **fields,
    )


# ---------------------------------------------------------------------------
# skill.convert
# ---------------------------------------------------------------------------


def convert_skill(
    name: str,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Convert a skill from its original format to CORTEX ultra-dense.

    The converted skill includes:
      - $0: ADAPTATIONS — empty section ready for future ADA entries
      - $1: IDENTITY — skill metadata
      - $2: DESCRIPTION — overview
      - $3: CANON — original content preserved as backup

    The original remains untouched in originals/.
    """
    arqux = _resolve_arqux_root(path)
    if arqux is None:
        return CortexOUT.error("no arqux root found", code="NOT_FOUND")

    from ..constants import PROTECTED_SKILLS

    if name in PROTECTED_SKILLS:
        return CortexOUT.error(
            f"skill {name!r} is a protected native skill and cannot be converted over",
            code="PROTECTED_SKILL",
        )

    src = arqux / ORIGINALS_DIR / f"{name}.skill.md"
    if not src.exists():
        return CortexOUT.error(
            f"original skill {name!r} not found in originals/",
            code="NOT_FOUND",
            hint="Use skill.import first to acquire the skill.",
        )

    dst = _skill_path(arqux, name)
    raw = src.read_text(encoding="utf-8")

    lines = raw.splitlines()
    lines[0].lstrip("#").strip() if lines else name
    first_lines = [l for l in lines[1:8] if l.startswith("#")]
    description = " ".join(l.lstrip("#").strip() for l in first_lines) or f"Imported skill: {name}"

    cortex_content = (
        "$1: IDENTITY\n"
        f"SKL:{name}{{source:\"imported\", format:\"cortex\", lines:{len(lines)}, file:\"{name}.skill.md\"}}\n"
        "\n"
        "$2: DESCRIPTION\n"
        f"DESC:overview{{{description}}}\n"
        "\n"
        "$3: CANON\n"
        "DESC:original_canon{\n"
        f"{raw}\n"
        "}\n"
        "\n"
        "$4: ADAPTATIONS\n"
        "# ADA entries are appended here as deviations are recorded.\n"
        "# When evolve is approved, entries move to the relevant section.\n"
    )

    cortex_write(path=str(dst), content=cortex_content)
    return CortexOUT.work(
        f"skill.convert ok name={name} cortex={len(cortex_content)}c original={len(raw)}c",
        name=name,
        format="cortex-ultra-dense",
        size=len(cortex_content),
        original_size=len(raw),
        location=str(dst),
        instruction=f"Skill {name!r} is now available in CORTEX format. "
                    f"Load from .arqux/skills/{name}.skill.md.",
    )


# ---------------------------------------------------------------------------
# skill.record
# ---------------------------------------------------------------------------


def record_adaptation(
    name: str,
    expected: str,
    actual: str,
    reason: str,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Record a deviation (ADA) from a skill.

    Writes the ADA entry directly into the skill file's ADAPTATIONS section.
    Accumulated ADAs drive skill evolution via skill.evolve.

    Parameters:
        name: Skill name (e.g. "oracle-apex").
        expected: What the skill said to do.
        actual: What was actually done.
        reason: Why the deviation occurred.
    """
    arqux = _resolve_arqux_root(path)
    if arqux is None:
        return CortexOUT.error("no arqux root found", code="NOT_FOUND")

    skill_path = _skill_path(arqux, name)
    if not skill_path.exists():
        return CortexOUT.error(
            f"skill {name!r} not found in .arqux/skills/",
            code="NOT_FOUND",
            hint="Use skill.import + skill.convert first.",
        )

    agent = (ctx or PermissionContext.from_env()).effective_agent
    attrs = (
        f"skill:{name!r}, expected:{expected!r}, actual:{actual!r}, "
        f"reason:{reason!r}, agent:{agent!r}, status:\"active\""
    )

    _append_ada_to_skill(skill_path, name, attrs)

    return CortexOUT.work(
        f"skill.record ok name={name} agent={agent}",
        name=name,
        expected=expected,
        actual=actual,
        reason=reason,
        agent=agent,
        stored_in="ADAPTATIONS section",
    )


# ---------------------------------------------------------------------------
# skill.evolve
# ---------------------------------------------------------------------------


def evolve_skill(
    name: str,
    adaptation_id: str,
    path: str | None = None,
    *,
    apply: bool = False,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Apply an approved adaptation to a skill.

    Finds the ADA entry in the skill file's $0: ADAPTATIONS section.
    When ``apply=False`` (default): shows the proposed change (dry-run).
    When ``apply=True``: marks the ADA as applied in $0 (preserves history).

    Parameters:
        name: Skill name.
        adaptation_id: The ADA entry selector (ADA:<name>).
        apply: If True, marks as applied. Default is dry-run.
    """
    arqux = _resolve_arqux_root(path)
    if arqux is None:
        return CortexOUT.error("no arqux root found", code="NOT_FOUND")

    skill_path = _skill_path(arqux, name)
    if not skill_path.exists():
        return CortexOUT.error(f"skill {name!r} not found in skills/", code="NOT_FOUND")

    content = skill_path.read_text(encoding="utf-8")

    # Find the $N: ADAPTATIONS section (operational entries cannot live in
    # $0 — E033 — so the section is numbered).
    span = _adaptations_span(content)
    if span is None:
        return CortexOUT.error(
            f"no ADAPTATIONS section found in skill {name!r}", code="NOT_FOUND"
        )
    sec_start, sec_end = span
    adapt_section = content[sec_start:sec_end]

    # Find the target ADA
    lines = adapt_section.splitlines()
    target_line = None
    for _i, line in enumerate(lines):
        if adaptation_id in line and '"active"' in line:
            target_line = line
            break

    if not target_line:
        return CortexOUT.error(
            f"adaptation {adaptation_id!r} not found (or already applied)",
            code="NOT_FOUND",
        )

    if not apply:
        return CortexOUT.work(
            f"skill.evolve dry-run name={name} adaptation={adaptation_id}",
            name=name,
            adaptation=adaptation_id,
            mode="dry_run",
            entry=target_line.strip(),
            instruction="Review the adaptation entry above. "
                        "Call with apply=true to mark it as applied.",
        )

    # Mark the ADA as applied in-place (change "active" → "applied")
    updated = content.replace(
        f'{target_line}',
        target_line.replace('status:"active"', 'status:"applied"'),
        1,
    )
    write_text_lf(skill_path, updated)
    from ..integrity import record_governance_write

    record_governance_write(skill_path)

    return CortexOUT.work(
        f"skill.evolve applied name={name} adaptation={adaptation_id}",
        name=name,
        adaptation=adaptation_id,
        mode="applied",
        note="ADA marked as applied in the ADAPTATIONS section. Entry preserved for history.",
    )


# ---------------------------------------------------------------------------
# skill.edit
# ---------------------------------------------------------------------------


def _replace_skill_section(body: str, section_id: str, new_content: str) -> str | None:
    """Replace a CORTEX section in a skill file.

    Section can be:
      - ``$0`` (bare, no title)
      - ``$1`` or ``$1: TITLE``
      - ``$2.1`` or ``$2.1: TITLE``

    The new_content should NOT include the section header —
    the original header is preserved. If new_content does include
    the header, it is stripped to avoid duplication.
    Returns the new body, or None if the section was not found.
    """
    normalized = str(section_id).lstrip("$")
    target_header = re.compile(rf"^\${re.escape(normalized)}(?::.*)?$")
    section_header = re.compile(r"^\$(\d+(?:\.\d+)?)(?::.*)?$")

    lines = body.splitlines(keepends=True)
    start = None
    for idx, line in enumerate(lines):
        if target_header.match(line.rstrip("\r\n")):
            start = idx
            break

    if start is None:
        return None

    end = len(lines)
    for idx in range(start + 1, len(lines)):
        match = section_header.match(lines[idx].rstrip("\r\n"))
        if match and match.group(1) != normalized:
            end = idx
            break

    hdr = lines[start].rstrip("\r\n")

    # Strip section header from new_content if present
    clean = new_content
    clean_lines = clean.lstrip().splitlines()
    if clean_lines and target_header.match(clean_lines[0].rstrip("\r\n")):
        first_lf = clean.index("\n") if "\n" in clean else len(clean)
        clean = clean[first_lf + 1:] if first_lf < len(clean) else ""
    clean = clean.strip()
    new_section = hdr + "\n" + clean + "\n"
    new_body = "".join(lines[:start]) + new_section + "".join(lines[end:])
    if new_body == body:
        return None
    return new_body


def edit_skill(
    name: str,
    content: str | None = None,
    section: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    scope: str | None = None,
    entry: dict[str, Any] | None = None,
) -> CortexOUT:
    """Edit (read or write) a skill file in .arqux/skills/.

    Without ``content``: returns the current content of the skill file.
    With ``content`` and no ``section``: atomically replaces the entire skill file.
    With ``content`` and ``section``: replaces only that section (e.g. ``$0``, ``$1``, ``$2.1``).
    With ``entry``: replaces one CORTEX body entry line (sigil, name, text) and validates the file.

    This is the governed alternative to direct file editing of skills.
    Skills are NOT governance state — they are working documents.

    BLP-009: ``content`` accepts a CORTEX entry string with keys
    ``name, body, section``. When the content parses as CORTEX and
    contains a ``body`` key, the parsed values override the individual
    ``name``, ``section`` params, and ``body`` becomes the actual
    content to write. Otherwise content is treated as raw text
    (retrocompatible).
    """
    roots = _candidate_arqux_roots(path, scope)
    if not roots:
        return CortexOUT.error("no arqux root found", code="NOT_FOUND")
    arqux = roots[0]

    # BLP-009: try to parse content as CORTEX. If it yields a 'body'
    # key, treat it as the CORTEX content form. Otherwise, treat as
    # raw text (retrocompatibility).
    raw_body: str | None = None
    content_ignored: list[str] = []
    if content:
        from ..cortex.parse_content import parse_content_entry, unused_content_keys
        parsed = parse_content_entry(content)
        if parsed and "body" in parsed:
            name = parsed.get("name", name)
            # 'section' from CORTEX overrides the param if present.
            parsed_section = parsed.get("section")
            if parsed_section:
                section = parsed_section
            raw_body = parsed["body"]
            content_ignored = unused_content_keys(
                parsed, {"name", "body", "section"}, raw=content,
            )
        else:
            raw_body = content

    skill_path: Path | None = None
    for root in roots:
        candidate = _skill_path(root, name)
        if candidate.exists():
            skill_path = candidate
            arqux = root
            break

    if skill_path is None:
        resolved = None
        for root in roots:
            resolved = resolve_skill(root, name)
            if resolved["ok"]:
                skill_path = resolved["path"]
                arqux = root
                break
        if skill_path is None:
            if resolved is not None and resolved["code"] == "INVALID_ARGS":
                return CortexOUT.error(
                    f"invalid skill name {name!r} (no traversal/absolute paths)",
                    code="INVALID_ARGS",
                )
            if raw_body is None or section:
                available: set[str] = set()
                candidates: list[str] = []
                for root in roots:
                    available.update(_available_skill_names(root))
                    if resolved is not None:
                        candidates.extend(resolved.get("candidates") or [])
                return CortexOUT.error(
                    f"skill {name!r} not found in .arqux/skills/",
                    code=(resolved or {}).get("code") or "NOT_FOUND",
                    candidates=candidates or None,
                    available_skills=sorted(available) or None,
                    hint="Use skill.list to see available skills.",
                )
            skill_path = _skill_path(arqux, name)

    if entry is not None:
        if not isinstance(entry, dict):
            return CortexOUT.error("entry must be an object", code="INVALID_ARGS")
        esig = str(entry.get("sigil") or "").strip().upper()
        ename = str(entry.get("name") or "").strip()
        etext = str(entry.get("text") or "").strip()
        match = re.match(r"^([A-Z][A-Z0-9_]*):([A-Za-z0-9_.-]+)\{.*\}$", etext)
        if not match or match.group(1) != esig or match.group(2) != ename or "\n" in etext:
            return CortexOUT.error(
                "entry.text must be one CORTEX line matching sigil and name",
                code="INVALID_ARGS",
            )
        current = skill_path.read_text(encoding="utf-8")
        split = current.find("$1:")
        if split == -1:
            return CortexOUT.error("skill has no $1 section", code="INVALID_ARGS")
        head, body = current[:split], current[split:]
        lines = body.splitlines()
        replaced = []
        found = False
        for line in lines:
            if re.match(rf"^{esig}:{re.escape(ename)}\{{", line):
                replaced.append(etext)
                found = True
            else:
                replaced.append(line)
        if not found:
            return CortexOUT.error(f"entry {esig}:{ename} not found", code="NOT_FOUND")
        candidate = head + "\n".join(replaced) + ("\n" if current.endswith("\n") else "")
        from ..core.policy_engine import evaluate_write_hooks
        violations = evaluate_write_hooks(skill_path, "skill.edit", candidate, when="pre")
        if violations:
            return CortexOUT.error(
                f"Policy hook blocked the write ({len(violations)} violation(s)).",
                code="POLICY_BLOCK",
                diagnostics=violations,
            )
        from ..cortex.codec_compat import verify_text
        if not verify_text(candidate).get("valid"):
            return CortexOUT.error(
                "skill candidate is not valid CORTEX", code="SKILL_INVALID"
            )
        write_text_lf(skill_path, candidate)
        from ..integrity import record_governance_write
        record_governance_write(skill_path)
        sync_brain(skill_path.parents[2], "skill.edit", detail=f"entry {esig}:{ename} of {name} written")
        return CortexOUT.work(
            f"skill.edit entry name={name} {esig}:{ename} size={len(candidate)}",
            name=name,
            path=str(skill_path),
            size=len(candidate),
            status="entry_written",
            sigil=esig,
            entry=ename,
        )

    if not raw_body:
        raw = skill_path.read_text(encoding="utf-8")
        return CortexOUT.work(
            f"skill.edit read name={name} size={len(raw)}",
            name=name,
            path=str(skill_path),
            size=len(raw),
            content=raw,
        )

    # BLP-006: policy gate on the body being written (section or full file).
    from ..core.policy_engine import evaluate_write_hooks

    violations = evaluate_write_hooks(skill_path, "skill.edit", raw_body, when="pre")
    if violations:
        return CortexOUT.error(
            f"Policy hook blocked the write ({len(violations)} violation(s)).",
            code="POLICY_BLOCK",
            diagnostics=violations,
        )

    if section:
        current = skill_path.read_text(encoding="utf-8")
        updated = _replace_skill_section(current, section, raw_body)
        if updated is None:
            return CortexOUT.error(
                f"section ${section} not found in skill {name!r}",
                code="NOT_FOUND",
                hint="Sections use CORTEX format: $0, $1, $2.1, etc.",
            )
        write_text_lf(skill_path, updated)
        from ..integrity import record_governance_write

        record_governance_write(skill_path)
        sync_brain(skill_path.parents[2], "skill.edit", detail=f"section ${section} of {name} written")
        fields: dict[str, Any] = {
            "name": name,
            "section": f"${section}",
            "size": len(raw_body),
            "status": "section_written",
        }
        if content_ignored:
            fields["content_ignored"] = content_ignored
        return CortexOUT.work(
            f"skill.edit section name={name} section=${section} size={len(raw_body)}",
            **fields,
        )

    skill_path.parent.mkdir(parents=True, exist_ok=True)
    write_text_lf(skill_path, raw_body)
    from ..integrity import record_governance_write

    record_governance_write(skill_path)
    sync_brain(skill_path.parents[2], "skill.edit", detail=f"full write of {name} ({len(raw_body)} bytes)")
    fields = {
        "name": name,
        "size": len(raw_body),
        "status": "written",
    }
    if content_ignored:
        fields["content_ignored"] = content_ignored
    return CortexOUT.work(
        f"skill.edit write name={name} size={len(raw_body)}",
        **fields,
    )


# ---------------------------------------------------------------------------
# skill.get (BLP-012)
# ---------------------------------------------------------------------------


def get_skill(
    name: str | None = None,
    content: str | None = None,
    path: str | None = None,
    ctx: PermissionContext | None = None,
    scope: str | None = None,
) -> CortexOUT:
    """Read a skill file via the universal resolver (BLP-012, read-only).

    Explicit read counterpart to the read branch of ``skill.edit`` —
    no mutations, ever. Accepts root names (``protocol``), relative
    subpaths (``<subdir>/<name>``) or unique nested names;
    ambiguity and not-found return actionable guidance.

    ``content`` accepts a CORTEX entry string with key ``name``
    (BLP-010 meta-handler pattern — parsed value overrides the param).
    """
    if content:
        from ..cortex.parse_content import parse_content_entry
        parsed = parse_content_entry(content)
        if parsed:
            name = parsed.get("name", name)

    if not name:
        return CortexOUT.error("name is required", code="INVALID_ARGS")

    roots = _candidate_arqux_roots(path, scope)
    if not roots:
        return CortexOUT.error("no arqux root found", code="NOT_FOUND")

    resolved = None
    matched_root = roots[0]
    for root in roots:
        candidate = resolve_skill(root, name)
        if candidate["ok"]:
            resolved = candidate
            matched_root = root
            break
        if resolved is None:
            resolved = candidate
    if resolved is None or not resolved["ok"]:
        available: set[str] = set()
        for root in roots:
            available.update(_available_skill_names(root))
        return CortexOUT.error(
            f"skill {name!r} not found in .arqux/skills/",
            code=(resolved or {}).get("code") or "NOT_FOUND",
            candidates=(resolved or {}).get("candidates") or None,
            available_skills=sorted(available) or None,
            hint="Use skill.list (root skills) or a relative path like '<subdir>/<name>'.",
        )

    skill_path = resolved["path"]
    raw = skill_path.read_text(encoding="utf-8")
    skills_dir = matched_root / SKILL_DIR
    return CortexOUT.work(
        f"skill.get ok name={name} size={len(raw)}",
        name=name,
        path=str(skill_path),
        relative_path=str(skill_path.relative_to(skills_dir)),
        size=len(raw),
        content=raw,
    )


# ---------------------------------------------------------------------------
# skill.list
# ---------------------------------------------------------------------------


def list_skills(
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """List all available skills in .arqux/skills/."""
    roots = _candidate_arqux_roots(path)
    if not roots:
        return CortexOUT.error("no arqux root found", code="NOT_FOUND")

    merged: dict[str, dict[str, Any]] = {}
    for root in roots:
        skills_dir = root / SKILL_DIR
        if not skills_dir.exists():
            continue
        originals_dir = root / ORIGINALS_DIR
        for f in sorted(skills_dir.glob("*.skill.md")):
            name = f.name.replace(".skill.md", "")
            if name in merged:
                continue
            content = f.read_text(encoding="utf-8")
            merged[name] = {
                "name": name,
                "size": len(content),
                "imported": (originals_dir / f.name).exists(),
                "adaptations": content.count("ADA:"),
            }

    available = [merged[k] for k in sorted(merged)]
    return CortexOUT.work(
        f"skills: {len(available)} available",
        count=len(available),
        skills=available,
    )


# ---------------------------------------------------------------------------
# skill.install (BLP-010)
# ---------------------------------------------------------------------------


def install_skill(
    source: str,
    name: str,
    *,
    content: str | None = None,
    dry_run: bool = False,
    path: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Install a skill: import + validate + register in brain.cortex SKILLS/SKL.

    BLP-010 meta-handler. Wraps:

    1. ``skill.import`` — stores the raw skill content in ``originals/``.
    2. Validation — checks the skill has a ``$0`` header (CORTEX form).
    3. Registration — appends an ``SKL`` entry to the brain SKILLS section.

    Args:
        source: Skill source (URL, marketplace, etc.).
        name: Skill name.
        content: Optional CORTEX content with keys ``source, name, body``.
            When provided, parsed values override individual params.
        dry_run: If True, report what would happen without modifying state.
        path: Path to workspace/project root.
        ctx: Permission context.
    """
    # Merge content CORTEX.
    raw_body: str | None = None
    content_ignored: list[str] = []
    if content:
        from ..cortex.parse_content import parse_content_entry, unused_content_keys
        parsed = parse_content_entry(content)
        if parsed and "body" in parsed:
            source = parsed.get("source", source)
            name = parsed.get("name", name)
            raw_body = parsed["body"]
            content_ignored = unused_content_keys(
                parsed, {"source", "name", "body"}, raw=content,
            )
        else:
            raw_body = content

    arqux = _resolve_arqux_root(path)
    if arqux is None:
        return CortexOUT.error("no arqux root found", code="NOT_FOUND")

    steps_report: list[dict[str, str]] = []

    # Step 1: import (store in originals/).
    if dry_run:
        steps_report.append({"step": "import", "status": "simulated"})
    else:
        if raw_body is None:
            return CortexOUT.error(
                "content (raw body) is required for install",
                code="INVALID_ARGS",
            )
        originals_dir = arqux / ORIGINALS_DIR
        originals_dir.mkdir(parents=True, exist_ok=True)
        dest = originals_dir / f"{name}.skill.md"
        if dest.exists():
            return CortexOUT.error(
                f"skill {name!r} already exists in originals/",
                code="ALREADY_EXISTS",
            )
        dest.write_text(raw_body, encoding="utf-8")
        from ..integrity import record_governance_write

        record_governance_write(dest)
        steps_report.append({"step": "import", "status": "done", "path": str(dest)})

    # Step 2: validate — check for $0 header.
    if raw_body is not None:
        has_header = "$0" in raw_body[:200] or "$1" in raw_body[:200]
        if has_header:
            steps_report.append({"step": "validate", "status": "passed"})
        else:
            steps_report.append({
                "step": "validate",
                "status": "warning",
                "reason": "no $0/$1 header found — skill may not be in CORTEX form",
            })
    else:
        steps_report.append({"step": "validate", "status": "skipped"})

    # Step 3: register in brain.cortex SKILLS/SKL.
    if dry_run:
        steps_report.append({"step": "register", "status": "simulated"})
    else:
        # Append SKL entry to the SKILLS-titled brain section (GRADIENT-12:
        # title resolution, never positional — $6 is canon OBJECTIVES).
        try:
            from ...core.state._crud import crud_section_id_for_title
            from ..state import find_write_project_root
            project_arqux = find_write_project_root(start=path)
            if project_arqux is not None:
                brain_path = project_arqux / "brain.cortex"
                if brain_path.exists():
                    skl_sec = crud_section_id_for_title(
                        brain_path, "SKILLS",
                        fallback=crud_section_id_for_title(
                            brain_path, "KNOWLEDGE", fallback="$3"),
                    )
                    result = crud_add(
                        brain_path,
                        skl_sec,
                        "SKL",
                        name,
                        f'source:"{source}", status:"installed"',
                        create_section=True, section_title="SKILLS",
                    )
                    if "error" in result:
                        raise RuntimeError(f"skill.register rejected: {result['error']}")
                    steps_report.append({
                        "step": "register",
                        "status": "done",
                        "path": str(brain_path),
                    })
                else:
                    steps_report.append({
                        "step": "register",
                        "status": "skipped",
                        "reason": "no brain.cortex found",
                    })
            else:
                steps_report.append({
                    "step": "register",
                    "status": "skipped",
                    "reason": "no project root found",
                })
        except Exception as exc:  # noqa: BLE001
            steps_report.append({
                "step": "register",
                "status": "failed",
                "reason": str(exc),
            })

    # PULSE.
    if not dry_run:
        try:
            from ..pulse import record_pulse
            from ..state import find_project_root as _fpr
            project_arqux = _fpr(start=path)
            if project_arqux is not None:
                agent = (ctx or PermissionContext.from_env()).effective_agent
                record_pulse(
                    project_arqux,
                    task_id="-",
                    kind="skill_install",
                    agent=agent,
                    payload=f"[skill.install] name={name} source={source}",
                )
        except Exception:  # noqa: BLE001
            pass

    fields: dict[str, Any] = {
        "name": name,
        "source": source,
        "dry_run": dry_run,
        "steps": steps_report,
    }
    if content_ignored:
        fields["content_ignored"] = content_ignored
    return CortexOUT.work(
        f"skill.install ok name={name} source={source} dry_run={dry_run} "
        f"steps={len(steps_report)}",
        **fields,
    )


handler_schemas = [
    {"name": "skill.import", "fn": import_skill, "description": "Acquire a skill from external source, store original in originals/. Accepts content as CORTEX with keys source, name, body (BLP-009).", "input_schema": {"type": "object", "properties": {"source": {"type": "string", "description": "Origin (marketplace, platform, url:...)"}, "name": {"type": "string", "description": "Skill name (e.g. oracle-apex)"}, "content": {"type": "string", "description": "Raw skill content, or CORTEX entry 'source:...,name:...,body:...' (BLP-009). Omit to get instructions first."}, "path": {"type": "string", "description": "Path to workspace/project root"}}, "required": ["source", "name"]}},
    {"name": "skill.convert", "fn": convert_skill, "description": "Convert a skill from original format to CORTEX ultra-dense.", "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Skill name"}, "path": {"type": "string"}}, "required": ["name"]}},
    {"name": "skill.record", "fn": record_adaptation, "description": "Record a deviation (ADA) when a skill does not match the real context.", "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Skill name"}, "expected": {"type": "string", "description": "What the skill says"}, "actual": {"type": "string", "description": "What was actually done"}, "reason": {"type": "string", "description": "Why the deviation occurred"}, "path": {"type": "string"}}, "required": ["name", "expected", "actual", "reason"]}},
    {"name": "skill.evolve", "fn": evolve_skill, "description": "Apply an approved adaptation to a skill. Default is dry-run.", "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Skill name"}, "adaptation_id": {"type": "string", "description": "Adaptation entry selector"}, "apply": {"type": "boolean", "default": False, "description": "If true, apply the evolution"}, "path": {"type": "string"}}, "required": ["name", "adaptation_id"]}},
    {"name": "skill.edit", "fn": edit_skill, "description": "Edit (read, write, or section-edit) a skill file in .arqux/skills/. Without content: returns the skill content. With content but no section: atomically replaces the entire skill file. With content and section: replaces only that CORTEX section (e.g. $0, $1, $2.1). Accepts content as CORTEX with keys name, body, section (BLP-009). scope=project|workspace selects the .arqux level when both exist.", "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Skill name (e.g. handlers)"}, "content": {"type": "string", "description": "New content, or CORTEX entry 'name:...,body:...,section:...' (BLP-009). Omit to read current content."}, "section": {"type": "string", "description": "Section ID to replace (e.g. $0, $1, $2.1). Only valid with content."},
                "entry": {"type": "object", "description": "Replace one body entry: {sigil, name, text} where text is a single CORTEX entry line."}, "scope": {"type": "string", "enum": ["project", "workspace"], "description": "Force project-level or workspace-level .arqux/skills."}, "path": {"type": "string", "description": "Path to workspace/project root"}}, "required": ["name"]}},
    {"name": "skill.list", "fn": list_skills, "description": "List all available skills in .arqux/skills/.", "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}}},
    {"name": "skill.get", "fn": get_skill, "description": "Read a skill file via the universal resolver (BLP-012) — read-only counterpart of skill.edit. Accepts root names, relative subpaths ('<subdir>/<name>') or unique nested names. NOT_FOUND/AMBIGUOUS return actionable guidance. Accepts content CORTEX with key name; scope=project|workspace selects the .arqux level.", "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Skill name or relative subpath (e.g. protocol, <subdir>/<skill>)"}, "content": {"type": "string", "description": "CORTEX content with key name (BLP-010)."}, "scope": {"type": "string", "enum": ["project", "workspace"], "description": "Force project-level or workspace-level .arqux/skills."}, "path": {"type": "string", "description": "Path to workspace/project root"}}, "required": ["name"]}},
    {"name": "skill.install", "fn": install_skill, "description": "Install a skill: import + validate + register in brain.cortex SKILLS/SKL (BLP-010 meta-handler). Supports dry_run mode.", "input_schema": {"type": "object", "properties": {"source": {"type": "string", "description": "Skill source."}, "name": {"type": "string", "description": "Skill name."}, "content": {"type": "string", "description": "CORTEX content with keys source, name, body."}, "dry_run": {"type": "boolean", "default": False, "description": "If true, report what would happen without modifying state."}, "path": {"type": "string"}}, "required": ["source", "name"]}},
]
