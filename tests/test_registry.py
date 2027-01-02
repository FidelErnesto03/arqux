"""Tests for the handler registry.

CYCLE-03 BLPs added:
- BLP-003: cortex.ref, cortex.format (+2)
- BLP-006: context.detect, context.full, identity.get (+3, new 'context' module)
- BLP-007: blueprint.synthesize (+1)
- BLP-008: session.bootstrap (+1)
- BLP-010: cortex.patch, cortex.migrate, task.run, skill.install, session.handoff, blueprint.execute (+6)
Total: 86 (was 73).
"""

from __future__ import annotations

from arqux.handlers import REGISTRY, handler_count, list_handlers
from arqux.handlers.handler import NANO_HANDLERS


def test_handler_count_is_135() -> None:
    """Total handler count is 135 (T-024 added cycle.update + cycle.read;BLP-023 added loop.*, 9 handlers;
    BLP-006 added cortex.corpus.*, 2 handlers; T1 added pulse.gc;
    identity.elevate added for brain→identity lesson elevation;
    backup protocol added cortex.restore_backup;
    CYCLE-18/T-004 added indicators.workspace;
    CYCLE-18/T-007 added indicators.project;
    CYCLE-18/T-008 added indicators.cycle;
    CYCLE-18/T-009 added indicators.blueprint;
    CYCLE-18/T-010 added indicators.task;
    hygiene added project.hygiene and workspace.hygiene;
    EXPERTA issues 2026-12-09 added cortex.archive, cortex.brain.stats,
    cortex.learn.inventory, cortex.learn.coverage, cortex.learn.consolidate
    and session.compact; the governance-access issue added
    governance.integrity.check). Issue 2026-12-06 added task.reopen.
    BLP-009 added secret.list and secret.verify (read-only vault metadata).
    The vault execution-channel issue added secret.exec_env; the policy-diagnostic
    issue added secret.policy.
    BLP-001 CYCLE-24 added secret.kinds and secret.use_plan.
    CYCLE-26 / BLP-001 added server.info and server.reload.
    CYCLE-26 / BLP-019 added template.list, template.get and template.refresh.
    CYCLE-26 / BLP-024 added config.list, config.get, config.set and
    config.validate (governed runtime configuration)."""
    assert handler_count() == 187


def test_handler_list_accepts_mcp_context() -> None:
    """The MCP wrapper injects ctx into every registered handler."""
    result = REGISTRY["handler.list"].fn("NANO", ctx=object())

    assert result["_total"] == len(NANO_HANDLERS)
    assert "handler" in result
    assert any(item["name"] == "handler.list" for item in result["handler"]["handlers"])


def test_mutating_handler_count() -> None:
    session_only = {"protocol.pause", "protocol.resume"}
    utility = {
        "cortex.read", "cortex.write", "cortex.verify", "cortex.render",
        "cortex.render.diagram", "cortex.render.validate_file",
        "cortex.file.validate",
        "cortex.learn", "cortex.learn.elevate",
        "cortex.ref", "cortex.format",
        "cortex.migrate",  # transform handler (utility)
        "identity.record", "identity.get",
        "identity.elevate",  # conditional-mutating (dry-run preview default)
        "skill.import", "skill.convert", "skill.record",
        "skill.evolve", "skill.list", "blueprint.read", "blueprint.list",
        "setup.plantuml", "session.context.get",
        "context.detect", "context.full",
        "session.bootstrap", "session.status", "session.resume",
        "template.list", "template.get",
    }
    excluded = session_only | utility
    mutating = [name for name in list_handlers() if name not in excluded]
    assert len(mutating) > 50


def test_handler_names_follow_module_convention() -> None:
    names = list_handlers()
    modules: set[str] = {
        "workspace", "project", "cycle", "task", "evidence", "issue", "protocol",
        "session", "assignment", "run", "room", "adapter", "cortex", "identity", "skill", "blueprint", "setup", "user",
        "context", "handler", "sync", "timelog", "loop", "indicators",
        "governance",
        "secret",
        "server",
        "template",
        "config",
    }
    for name in names:
        module = name.split(".", 1)[0]
        assert module in modules, f"unknown module for handler: {name}"


def test_each_handler_has_spec() -> None:
    for name, spec in REGISTRY.items():
        assert spec.name == name
        assert callable(spec.fn)
        assert isinstance(spec.description, str) and len(spec.description) > 0
        assert isinstance(spec.input_schema, dict)
        assert spec.input_schema.get("type") == "object"


def test_docs_stay_in_sync_with_registry() -> None:
    """REQ-003: PERMISSIONS.md (ES+EN) and HANDLERS.md must mirror REGISTRY.

    The generated blocks carry the authoritative count; the prose must not
    hardcode a stale number. Drift means someone edited by hand or forgot
    to regenerate — this test is the tripwire.
    """
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    total = len(REGISTRY)

    for rel in ("PERMISSIONS.md", "docs/en/root/PERMISSIONS.md"):
        text = (root / rel).read_text(encoding="utf-8")
        m = re.search(r"<!-- (\d+) handlers —", text)
        assert m, f"{rel}: GENERATED count marker missing"
        assert int(m.group(1)) == total, (
            f"{rel}: generated table says {m.group(1)} handlers, "
            f"registry has {total} — regenerate with "
            "scripts/generate_permissions_md.py"
        )
        missing = [n for n in REGISTRY if f"| `{n}` |" not in text]
        assert not missing, f"{rel}: table missing rows for {missing}"
        # Prose outside the GENERATED block must not hardcode a handler or
        # row count: the generated marker is authoritative and prose phrasing
        # stays count-free so it cannot drift again. Two or more digits keeps
        # legitimate singles ("3 handlers require HMAC") from tripping this.
        begin = text.find("<!-- GENERATED:PERMISSIONS_TABLE")
        end = text.find("<!-- /GENERATED:PERMISSIONS_TABLE -->")
        assert begin != -1 and end != -1 and end > begin, (
            f"{rel}: GENERATED:PERMISSIONS_TABLE markers missing"
        )
        block_start = text.rfind("\n", 0, begin) + 1
        block_end = text.find("\n", end)
        block_end = len(text) if block_end == -1 else block_end + 1
        prose = text[:block_start] + text[block_end:]
        stale = re.findall(
            r"\b\d{2,}\s+handlers?\b|\b\d{2,}\s+rows?\b", prose, re.IGNORECASE
        )
        assert not stale, (
            f"{rel}: prose hardcodes a handler/row count {stale} — "
            "keep counts out of prose; the GENERATED block is authoritative"
        )

    handlers_md = (root / "HANDLERS.md").read_text(encoding="utf-8")
    m = re.search(r"Total: \*\*(\d+)\*\* handlers", handlers_md)
    assert m, "HANDLERS.md: total marker missing"
    assert int(m.group(1)) == total, (
        f"HANDLERS.md says {m.group(1)} handlers, registry has {total} — "
        "regenerate with scripts/generate_handlers_md.py"
    )
    missing = [n for n in REGISTRY if f"### `{n}`" not in handlers_md]
    assert not missing, f"HANDLERS.md missing sections for {missing}"


def test_architecture_box_sums_to_registry() -> None:
    """The ASCII box in ARCHITECTURE.md (ES+EN) lists per-module handler
    counts between the 'Handler Registry' header and the box's bottom
    border. Those counts must mirror the live registry — a stale number
    there (e.g. 'cortex 23' when cortex has 24) silently drifts from
    HANDLERS.md and the permissions table."""
    import re
    from collections import Counter
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    pair_re = re.compile(r"([a-z_]+)\s+(\d+)")
    expected = Counter(name.split(".", 1)[0] for name in REGISTRY)

    for rel in ("ARCHITECTURE.md", "docs/en/root/ARCHITECTURE.md"):
        lines = (root / rel).read_text(encoding="utf-8").splitlines()
        try:
            anchor = next(
                i
                for i, line in enumerate(lines)
                if "Handler Registry — src/arqux/handlers/" in line
            )
        except StopIteration:
            raise AssertionError(f"{rel}: Handler Registry box not found")
        counts: dict[str, int] = {}
        for line in lines[anchor + 1 :]:
            if not line.startswith("│"):
                break
            for name, num in pair_re.findall(line):
                counts[name] = int(num)
        assert counts, f"{rel}: no module counts found in Handler Registry box"
        assert counts == dict(expected), (
            f"{rel}: Handler Registry box {counts} != registry "
            f"{dict(expected)} — update the box to match REGISTRY"
        )
        assert sum(counts.values()) == len(REGISTRY)


def test_module_handler_counts() -> None:
    expected = {
        "blueprint": 16,  # +1: blueprint.frontmatter.update (BLP-003)
        "context": 2,
        "cortex": 29,  # +5: archive, brain.stats, learn.inventory/coverage/consolidate
        "cycle": 8,  # +2: cycle.update + cycle.read (T-024)
        "evidence": 3,
        "identity": 5,  # +2: identity.get, identity.switch (BLP-011); +1: identity.elevate
        "handler": 2,  # +1: handler.how_to (BLP-012)
        "indicators": 6,  # T-004..T-010: ws, project, cycle, blp, task; +1 indicators.coordination
        "issue": 4,  # T-027: issue.create/update/list/read
        "loop": 9,  # BLP-023: autonomous loop commands
        "project": 6,  # +1: project.hygiene
        "protocol": 5,
        "session": 14,  # +3 participant; +1 session.retention (BLP-020)
        "assignment": 8,  # BLP-017: create/read/list/accept/reject/cancel/transfer/complete
        "run": 10,  # BLP-018: create/activate/heartbeat/pause/resume/close/release/recover/read/list
        "room": 7,  # BLP-019: create/read/list/set_mode/close; BLP-021: message_send/message_list
        "adapter": 1,  # BLP-019: list
        "setup": 1,
        "skill": 8,  # +2: skill.install, skill.get (BLP-012)
        "task": 9,  # +1: task.run; +1: task.reopen (issue 2026-12-06)
        "workspace": 4,  # +1: workspace.hygiene
        "governance": 3,  # +1: governance.preflight (BLP-007)
        "secret": 9,  # BLP-009/010 + BLP-001 CYCLE-24 + BLP-012: list, verify, exec_env, policy, policy.get, policy.list, kinds, use_plan, grant.list
        "server": 2,  # CYCLE-26 / BLP-001: server.info, server.reload
        "template": 3,  # CYCLE-26 / BLP-019: template.list, template.get, template.refresh
        "user": 2,  # BLP-023 CYCLE-26: user.record, user.get
    }
    counts: dict[str, int] = {}
    for name in list_handlers():
        module = name.split(".", 1)[0]
        counts[module] = counts.get(module, 0) + 1
    for module, count in expected.items():
        assert counts.get(module, 0) == count, (
            f"{module}: expected {count}, got {counts.get(module, 0)}"
        )
