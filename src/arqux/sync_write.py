"""brain.cortex write path — ``sync_brain`` applied after a mutation.

``sync_brain`` refreshes ``WRK:current`` (and ``FCS:current`` when a focus is
given), merges the requested metrics into ``KNOWLEDGE`` in a single rewrite,
and then pushes the counters to the workspace meta-brain.

It is fail-silent by contract: any error is logged and swallowed, because it
runs after the mutation already succeeded and must never interrupt the calling
handler. The project brain receives filesystem-truth counters; the meta-brain
event retains the explicit counters supplied by the mutation, so ``sync.run``
observability is not lost.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

from .sync_meta import _sync_meta_brain

logger = logging.getLogger(__name__)


def sync_brain(
    project_root: Path,
    event: str,
    *,
    focus: str | None = None,
    focus_create_only: bool = False,
    metrics: dict[str, Any] | None = None,
    detail: str = "",
    cycle: str | None = None,
) -> None:
    """Update brain.cortex after a successful handler mutation.

    This function is **fail-silent**: any error is logged and swallowed.
    It never interrupts the calling handler.

    Parameters
    ----------
    project_root:
        Path to project root. Can be either:
        - The actual project root (has ``.arqux/`` subdirectory)
        - The ``.arqux/`` directory itself (as returned by
          ``state.find_project_root()``)
        The function auto-detects which case it is.
    event:
        Canonical event name, e.g. `blueprint.complete`.
    focus:
        If provided, updates ``FCS:current`` in brain.cortex.
    focus_create_only:
        When True, an existing ``FCS:current`` keeps its ``what`` — only
        ``updated``/``event`` are refreshed. The generic *focus* text is
        written only when no FCS entry exists yet.
    metrics:
        Optional dict of counters to merge into brain.cortex.
    detail:
        Optional human-readable detail about the event.
    """
    if project_root is None:
        logger.warning("sync_brain: project_root is None, skipping")
        return

    try:
        from arqux.state import _resolve_brain_path
        brain_path = _resolve_brain_path(project_root)
    except ImportError:
        from arqux.constants import ARQUX_DIR, BRAIN_CORTEX
        if project_root.name == ARQUX_DIR:
            brain_path = project_root / BRAIN_CORTEX
        elif (project_root / ARQUX_DIR / BRAIN_CORTEX).exists():
            brain_path = project_root / ARQUX_DIR / BRAIN_CORTEX
        else:
            brain_path = project_root / BRAIN_CORTEX

    if not brain_path.exists():
        logger.debug(
            "sync_brain: brain.cortex not found at %s, skipping (this is normal for new workspaces)",
            brain_path,
        )
        return

    try:
        from arqux.cortex.atomic import atomic_write_json
        from arqux.cortex.crud import add_entry, select_entries, update_entry
        from arqux.cortex.reader import cortex_to_dict
    except ImportError:
        logger.warning("sync_brain: cortex components not available, skipping")
        return

    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    current_text = f"{event}: {detail}" if detail else event

    try:
        doc = cortex_to_dict(brain_path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("sync_brain: failed to read brain (continuing)")
        return

    changed = False

    # GRADIENT-12: resolve target sections by title — positional slots
    # legitimately differ between layouts (legacy vs canon).
    def _sec(title: str, fallback: str) -> str:
        return _sec_title(doc, title, fallback)

    # BLP-006: sync_brain is the SECOND writer of WRK:current. Signing only
    # the checkpoint would leave half the shared slot attributable. The
    # session is resolved best-effort: this function is fail-silent by
    # design, so an unavailable session stays "" rather than blocking.
    try:
        from arqux.session_identity import current_session_ref

        _execution = None
        try:
            from arqux.execution import authoritative_execution_key

            _execution = authoritative_execution_key()
        except Exception:  # noqa: BLE001
            _execution = None
        _writer_ses = current_session_ref(project_root, _execution) or ""
    except Exception:  # noqa: BLE001
        _writer_ses = ""

    try:
        update_entry(
            doc,
            f"{_sec('ACTIVE_CONTEXT', '$7')}/WRK:current",
            set_={
                "phase": "current",
                "current": current_text,
                "blocked": "no",
                "updated": ts,
                "event": event,
                "ses": _writer_ses,
            },
        )
        changed = True
    except Exception:
        logger.exception("sync_brain: failed to update WRK:current @ ACTIVE_CONTEXT (continuing)")

    if focus:
        fcs_sec = _sec("FOCUS", "$5")
        try:
            if select_entries(doc, f"{fcs_sec}/FCS:current"):
                set_ = {"updated": ts, "event": event}
                if cycle:
                    # BLP-005 H-02: FCS.cycle is what routes later lookups.
                    # Leaving it untouched while writing a focus that mentions
                    # another cycle produces an internally contradictory entry.
                    set_["cycle"] = cycle
                if not focus_create_only:
                    set_.update({
                        "what": focus,
                        "priority": "medium",
                        "status": "current",
                    })
                update_entry(doc, f"{fcs_sec}/FCS:current", set_=set_)
                changed = True
            elif focus_create_only:
                add_entry(
                    doc,
                    fcs_sec,
                    "FCS",
                    "current",
                    {
                        "name": "current",
                        "what": focus,
                        "priority": "medium",
                        "status": "current",
                        "survive": "work",
                        "updated": ts,
                        "event": event,
                        **({"cycle": cycle} if cycle else {}),
                    },
                    create_section=True,
                )
                changed = True
            else:
                logger.debug("sync_brain: no FCS:current in FOCUS to update (continuing)")
        except Exception:
            logger.exception("sync_brain: failed to update FCS:current in FOCUS (continuing)")

    requested_metrics = dict(metrics or {})
    if metrics and _upsert_metrics(doc, metrics, ts):
        changed = True

    if changed:
        try:
            atomic_write_json(doc, str(brain_path))
        except Exception:
            logger.exception("sync_brain: failed to write brain (continuing)")

    if metrics:
        # The project brain receives filesystem-truth counters, while the
        # meta-brain event retains explicit counters supplied by the mutation.
        # This keeps sync.run observability intact without making a caller's
        # event appear to have been ignored.
        _sync_meta_brain(project_root, requested_metrics, event, ts)


def _upsert_metrics(doc: dict[str, Any], metrics: dict[str, Any], ts: str) -> bool:
    """Upsert KNW:<metric> entries in the KNOWLEDGE section by name.

    Existing entries are updated in place (value/updated/content); new
    metrics are appended. Metrics are skipped when KNOWLEDGE is absent.
    """
    from arqux.cortex.crud import add_entry, select_entries, update_entry

    changed = False
    for key, value in metrics.items():
        knw_status = "done" if key == "tasks_done" else "current"
        attrs = {
            "name": key,
            "value": str(value),
            "updated": ts,
            "topic": "metrics",
            "content": f"metric {key}={value}",
            "status": knw_status,
        }
        try:
            knw_sec = _sec_title(doc, "KNOWLEDGE", "$3")
            if select_entries(doc, f"{knw_sec}/KNW:{key}"):
                update_entry(doc, f"{knw_sec}/KNW:{key}", set_=attrs)
            else:
                add_entry(doc, knw_sec, "KNW", key, attrs, create_section=False)
        except Exception:
            logger.debug("sync_brain: failed to upsert metric %s=%s (continuing)", key, value)
            continue
        changed = True
    return changed


def _sec_title(doc: dict[str, Any], title: str, fallback: str) -> str:
    """Resolve a section id by title inside an already-parsed doc."""
    want = title.upper()
    for s in doc.get("sections") or []:
        if isinstance(s, dict) and str(s.get("title") or "").upper() == want:
            sid = str(s.get("id") or "").strip()
            if sid:
                return sid if sid.startswith("$") else f"${sid}"
    return fallback
