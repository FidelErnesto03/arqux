"""Governance integrity and protocol handlers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..constants import ARQUX_DIR, BRAIN_CORTEX, META_BRAIN_CORTEX
from ..cortex_out import CortexOUT
from ..integrity import check_integrity, collect_integrity_hashes
from ..permissions import PermissionContext
from ..state import find_project_root

# Canonical domain catalog (BLP-012 §6). ``blp`` owns the domain view; a
# domain whose BLP has not executed yet reports itself as pending.
DOMAIN_CATALOG: dict[str, dict[str, object]] = {
    "blueprint": {"blp": "BLP-011", "stateful": True},
    "cycle": {"blp": "BLP-013", "stateful": True},
    "task": {"blp": "BLP-013", "stateful": True},
    "session": {"blp": "BLP-013", "stateful": True},
    "loop": {"blp": "BLP-013", "stateful": True},
    "cortex": {"blp": "BLP-014", "stateful": False},
    "skill": {"blp": "BLP-014", "stateful": False},
    "issue": {"blp": "BLP-014", "stateful": False},
    "evidence": {"blp": "BLP-014", "stateful": False},
    "timelog": {"blp": "BLP-014", "stateful": False},
    "workspace": {"blp": "BLP-015", "stateful": False},
    "project": {"blp": "BLP-015", "stateful": False},
    "identity": {"blp": "BLP-015", "stateful": False},
    "vault": {"blp": "BLP-015", "stateful": False},
    "handlers": {"blp": "BLP-015", "stateful": False},
    "directives": {"blp": "BLP-015", "stateful": False},
}

PROTOCOL_PRINCIPLES: tuple[str, ...] = (
    "OPP-1_introspection",
    "OPP-2_manual",
    "OPP-3_instructive_error",
    "OPP-4_provenance",
    "OPP-5_diagnostic",
    "OPP-6_deterministic_read",
    "OPP-7_uniform_contract",
    "OPP-8_ergonomic_boot",
)


def _resolve_governance_root(path: str | None) -> Path | None:
    """Resolve a project root or a workspace .arqux (meta-brain, no brain).

    ``find_project_root`` requires ``brain.cortex`` and therefore rejects the
    workspace level. The integrity registry is meaningful there too
    (identities, skills, meta-brain, context, templates), so resolve it
    explicitly before falling back to the project detector.
    """
    import os

    raw = Path(path or os.getcwd()).expanduser().resolve()
    if raw.name == ARQUX_DIR and (raw / META_BRAIN_CORTEX).is_file():
        return raw
    if (
        (raw / ARQUX_DIR / META_BRAIN_CORTEX).is_file()
        and not (raw / ARQUX_DIR / BRAIN_CORTEX).is_file()
    ):
        return raw
    return find_project_root(start=str(raw))


def integrity_check_handler(
    path: str | None = None,
    baseline: bool = False,
    include_hashes: bool = False,
    paths: list[str] | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Compare governance files with the integrity registry.

    ``baseline=true`` (re)builds the registry from the current files; after
    that every governed write refreshes its entry automatically. A normal
    check reports files changed, missing or created outside the handlers.
    ``include_hashes=true`` is a read-only view (BLP-010): it returns the
    current/registered sha256, size, revision and state for tracked files,
    optionally filtered by relative ``paths`` inside .arqux.
    """
    if baseline and include_hashes:
        return CortexOUT.error(
            "baseline=true and include_hashes=true cannot be combined: baseline "
            "rebuilds the registry (mutating) while include_hashes is read-only",
            code="INVALID_ARGS",
        )
    root = _resolve_governance_root(path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")
    result = check_integrity(root, baseline=baseline)
    if result.get("error"):
        return CortexOUT.error(str(result["error"]), code=result.get("code", "INTEGRITY_ERROR"))
    if include_hashes:
        try:
            hashes = collect_integrity_hashes(root, paths)
        except ValueError as exc:
            return CortexOUT.error(str(exc), code="INVALID_ARGS")
        result = {
            **result,
            "hashes": hashes,
            "hash_count": len(hashes),
            "root": str(root),
            "read_only": True,
        }
    return CortexOUT.work(
        f"governance.integrity.check ok mode={result['mode']} "
        f"checked={result.get('checked', result.get('tracked', 0))}",
        **result,
    )


def _domain_entry(manual, domain: str) -> dict[str, object]:
    from ..protocol_views import VIEWS

    meta = DOMAIN_CATALOG[domain]
    guide = manual.get(domain)
    return {
        "domain": domain,
        "blp_ref": meta["blp"],
        "stateful": meta["stateful"],
        "adopted": domain in VIEWS,
        "manual_ref": guide["manual_ref"] if guide else manual.manual_ref(domain),
        "manual_available": guide is not None,
    }


def protocol_handler(
    domain: str | None = None,
    id: str | None = None,
    action: str = "view",
    path: str | None = None,
    cycle: str | None = None,
    ctx: PermissionContext | None = None,
    *,
    scope: str = "current", file: str = "", query: str = "", layer: str = "",
    offset: int = 0, limit: int = 30, case_id: str = "", review: dict | None = None,
) -> CortexOUT:
    """One portal for the operation protocol: index, domain view, conformance.

    Only action=review may write a deliberation. A domain whose BLP has not executed reports ``adopted=false``
    and names its ``blp_ref`` instead of pretending to be available.
    """
    from ..core.protocol import ManualIndex, instructive_error, protocol_envelope

    manual = ManualIndex()
    action = (action or "view").strip().lower()

    if action in ("explore","reviews","review") or review is not None:
        from ..deliberation import ReviewError, change, explore
        try:
            if action=="review":
                result=change(path,scope,review,ctx or PermissionContext.from_env())
            elif review is not None:
                raise ReviewError("USE_REVIEW_ACTION")
            else:
                result=explore(path,action,scope,file,query,offset,limit,layer,case_id)
            return CortexOUT.work("governance.protocol "+action,**result)
        except ReviewError as exc:
            return CortexOUT.error("Refresh the source and review its scope",code=str(exc))
        except (OSError,ValueError,TypeError):
            return CortexOUT.error("Cannot read governance state",code="GOVERNANCE_UNAVAILABLE")
    if action == "index":
        items = [_domain_entry(manual, d) for d in sorted(DOMAIN_CATALOG)]
        return CortexOUT.work(
            f"governance.protocol ok action=index domains={len(items)}",
            domains=len(items),
            items=items,
            manual_ref=manual.manual_ref(manual.ROOT_TOPIC),
        )

    if action == "conformance":
        matrix: dict[str, dict[str, object]] = {}
        for name in sorted(DOMAIN_CATALOG):
            entry = _domain_entry(manual, name)
            row: dict[str, object] = {"_blp_ref": entry["blp_ref"]}
            for principle in PROTOCOL_PRINCIPLES:
                if principle == "OPP-2_manual":
                    status = "pass" if entry["manual_available"] else "gap"
                    reason = (
                        "manual entry present"
                        if status == "pass"
                        else "manual entry missing"
                    )
                elif principle == "OPP-1_introspection" and entry["adopted"]:
                    status = "pass"
                    reason = "domain view adopted"
                else:
                    status = "pending"
                    reason = f"domain view owned by {entry['blp_ref']}"
                row[principle] = {"status": status, "reason": reason}
            matrix[name] = row
        flat = [
            cell["status"]
            for row in matrix.values()
            for key, cell in row.items()
            if not key.startswith("_")
        ]
        counts = {state: flat.count(state) for state in ("pass", "gap", "pending")}
        return CortexOUT.work(
            f"governance.protocol ok action=conformance domains={len(matrix)}",
            domains=len(matrix),
            principles=list(PROTOCOL_PRINCIPLES),
            matrix=matrix,
            counts=counts,
            manual_ref=manual.manual_ref(manual.ROOT_TOPIC),
        )

    if action != "view":
        return instructive_error(
            "INVALID_ARGS",
            f"unknown action: {action}",
            next_command="governance.protocol(action='index')",
            manual_ref=manual.manual_ref(manual.ROOT_TOPIC),
            allowed_actions=["index", "view", "conformance"],
        )

    if not domain:
        return instructive_error(
            "INVALID_ARGS",
            "domain is required for action=view",
            next_command="governance.protocol(action='index')",
            manual_ref=manual.manual_ref(manual.ROOT_TOPIC),
            allowed_domains=sorted(DOMAIN_CATALOG),
        )

    if domain not in DOMAIN_CATALOG:
        return instructive_error(
            "NOT_FOUND",
            f"unknown domain: {domain}",
            next_command="governance.protocol(action='index')",
            manual_ref=manual.manual_ref(manual.ROOT_TOPIC),
            allowed_domains=sorted(DOMAIN_CATALOG),
        )

    entry = _domain_entry(manual, domain)

    if entry["adopted"]:
        import os

        from ..protocol_views import VIEWS

        root = Path(path or os.getcwd()).expanduser().resolve()
        envelope = VIEWS[domain](root, id or "", cycle)
        envelope.update(
            {
                "adopted": True,
                "blp_ref": entry["blp_ref"],
                "stateful": entry["stateful"],
                "manual_available": entry["manual_available"],
            }
        )
        return CortexOUT.work(
            f"governance.protocol ok domain={domain} adopted=true", **envelope
        )

    envelope = protocol_envelope(
        domain,
        state=None,
        next_legal=[],
        blocking=[f"domain_view_not_adopted:{entry['blp_ref']}"],
        commands={},
        evidence_pending=[],
        provenance=None,
        manual_ref=entry["manual_ref"],
    )
    envelope.update(
        {
            "adopted": entry["adopted"],
            "blp_ref": entry["blp_ref"],
            "stateful": entry["stateful"],
            "manual_available": entry["manual_available"],
        }
    )
    return CortexOUT.work(f"governance.protocol ok domain={domain}", **envelope)


def preflight_handler(
    path: str | None = None,
    artifact: str | None = None,
    ctx: PermissionContext | None = None,
) -> CortexOUT:
    """Declarative preflight for governed writes (audit H-06, issue D-03).

    Reports whether the current governance state would make a write
    *governed*: a session bound to this execution, an open cycle and a
    claimed (in_progress) blueprint. ADVISORY — it informs; it cannot
    block a native write (AXM:native_read_limit / C3). Call it before
    touching project artifacts outside ``.arqux/``.
    """
    root = find_project_root(start=path)
    if root is None:
        return CortexOUT.error("no project initialized", code="NOT_FOUND")

    from ..cortex_out import _out_fields
    from .blueprint._read import list_blueprints
    from .cycle import current_cycle
    from .session_lifecycle import status as session_status

    sess = _out_fields(session_status(path=str(root), ctx=ctx))
    session_bound = bool(sess.get("session_ref")) and sess.get("state") == "open"

    cur = _out_fields(current_cycle(path=str(root), ctx=ctx))
    open_cycles = cur.get("open_cycles") or []

    blps = _out_fields(list_blueprints(path=str(root), status="in_progress"))
    claimed = [
        {"id": b.get("id"), "executor": b.get("executor"), "cycle": b.get("cycle")}
        for b in (blps.get("blueprints") or [])
    ]

    governed_zone = None
    if artifact:
        try:
            rel = Path(artifact).expanduser().resolve().relative_to(root)
            governed_zone = rel.parts[0] == ARQUX_DIR if rel.parts else False
        except (OSError, ValueError):
            governed_zone = False

    legs = {
        "session_bound": session_bound,
        "cycle_open": bool(open_cycles),
        "claimed_blp": bool(claimed),
    }
    verdict = "governed" if all(legs.values()) else "ungoverned"
    missing = [k for k, ok in legs.items() if not ok]
    fields: dict[str, Any] = {
        "project": str(root),
        "session_bound": session_bound,
        "session_ref": sess.get("session_ref") or "",
        "cycle_open": bool(open_cycles),
        "open_cycles": open_cycles,
        "claimed_blps": claimed,
        "claimed_blp": bool(claimed),
        "verdict": verdict,
        "advisory": True,
        "advisory_note": (
            "preflight informs; it cannot block a native write — the "
            "detection of ungoverned writes is governance.integrity.check "
            "(C2), not this verdict"
        ),
    }
    if artifact:
        fields["artifact"] = artifact
        fields["governed_zone"] = governed_zone
    if missing:
        fields["missing"] = missing
        fields["next_command"] = (
            "session.context_set(project, scope) to bind; blueprint.claim "
            "for the BLP that owns the artifact"
        )
    return CortexOUT.work(
        f"governance.preflight ok verdict={verdict}",
        **fields,
    )


handler_schemas = [
    {
        "name": "governance.integrity.check",
        "fn": integrity_check_handler,
        "description": (
            "Compare governance files (.arqux cycles, blueprints, manifests, "
            "identities, skills, issues, brain) with the integrity registry and "
            "report files changed, missing or created outside the handlers. "
            "include_hashes=true is a read-only fingerprint of tracked files "
            "(sha256 actual/registrado, size, revision, state), optionally "
            "filtered by relative paths inside .arqux. "
            "baseline=true (re)builds the registry; after that every governed "
            "write refreshes its entry automatically. Channel-agnostic: it "
            "detects native edits by any agent or tool."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root or .arqux directory."},
                "baseline": {
                    "type": "boolean",
                    "default": False,
                    "description": "Build/refresh the registry from current files (mutating).",
                },
                "include_hashes": {
                    "type": "boolean",
                    "default": False,
                    "description": "Read-only: include current/registered hashes and state of tracked files.",
                },
                "paths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional relative paths inside .arqux to filter include_hashes.",
                },
            },
        },
    },
    {
        "name": "governance.preflight",
        "fn": preflight_handler,
        "description": (
            "Declarative preflight for governed writes (audit H-06, issue "
            "D-03): reports session_bound, cycle_open, claimed_blps and an "
            "advisory governed|ungoverned verdict before touching project "
            "artifacts outside .arqux/. It informs; it cannot block a "
            "native write — detection is governance.integrity.check."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project root."},
                "artifact": {
                    "type": "string",
                    "description": "Optional artifact path to classify (inside/outside .arqux).",
                },
            },
        },
    },
    {
        "name": "governance.protocol",
        "fn": protocol_handler,
        "description": (
            "Portal of the ArqUX operation protocol (BLP-012). action=index "
            "lists the sixteen domains with their manual reference and owning "
            "BLP; action=view returns the common envelope for one domain "
            "(state, next_legal, blocking, commands, manual_ref) and reports "
            "adopted=false with blp_ref while its BLP has not executed; "
            "action=conformance returns the principle x domain matrix with "
            "pass/gap/pending. explore: scope, file, query or layer for evidence and routes. "
            "reviews: advisory cases, case_id for history. Only review writes a separate case. "
            "Use review={op:propose,share:true,file,revision,observation,proposal,when,exception,point} "
            "for an explicitly shared, non-binding case. Amend with id, etag, revision, comment and reformulation. Withdraw with id and etag. A review is never authority to edit the source."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "domain": {
                    "type": "string",
                    "description": "Domain to view (blueprint, cycle, task, session, loop, cortex, skill, issue, evidence, timelog, workspace, project, identity, vault, handlers, directives).",
                },
                "id": {"type": "string", "description": "Artifact identifier for the domain view."},
                "action": {
                    "type": "string",
                    "enum": ["index", "view", "conformance","explore","reviews","review"],
                    "default": "view",
                },
                "path": {"type": "string", "description": "Project root."},
                "cycle": {"type": "string", "description": "Cycle to disambiguate the artifact."},
                "scope":{"type":"string","description":"Scope id from explore. Defaults to current."},
                "file":{"type":"string","description":"Relative id from explore, optional."},
                "query":{"type":"string","maxLength":200},
                "layer":{"type":"string","description":"Layer on explore, case state on reviews."},
                "case_id":{"type":"string"},
                "limit":{"type":"integer","minimum":1,"maximum":80},
                "offset":{"type":"integer","minimum":0},
                "review":{"type":"object","required":["op"],"properties":{"op":{"enum":["propose","amend","withdraw"]},"share":{"type":"boolean"}}},
            },
        },
    },
]
