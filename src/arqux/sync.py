"""sync_brain — update brain.cortex after handler mutations.

v0.4.3 (patched): cleaned up stale PATCH: docstring (P1-K).

This module is fail-silent: any error is logged and swallowed.
It never interrupts the calling handler.

This file is the import surface only. The implementation lives in:

    sync_metrics.py         filesystem scan/count + metric upsert
    sync_meta.py            meta-brain registry (DOM) records
    sync_write.py           brain.cortex write path (sync_brain)
    sync_cycle_manifest.py  cycle MANIFEST §6/§7 derivation
    sync_reconcile.py       reconcile_brain / reconcile_cycle / workspace

Every name that used to live here is re-exported, so ``import arqux.sync`` and
``from arqux.sync import <name>`` keep working unchanged.
"""

from __future__ import annotations

import logging

from .sync_cycle_manifest import (  # noqa: F401
    _OPERATOR_BLOCK_RE,
    MANIFEST_GATE_KEYS,
    _body_title,
    _build_blp_index,
    _build_cycle_metrics,
    _cell,
    _fm_val,
    _operator_block,
    _read_blp_objective,
    _read_gate_table,
    _replace_marked_section,
    _resolve_governor,
    _rewrite_manifest,
    _scan_cycle_blueprints,
    _scan_cycle_tasks,
    _set_fm_scalar,
    _split_frontmatter,
    _sync_manifest_frontmatter,
    _write_gate_block,
)
from .sync_meta import (  # noqa: F401
    _dedupe_meta_dom,
    _dom_identity,
    _dom_score,
    _meta_registry_sec,
    _meta_self_dom,
    _normalize_dom_name,
    _project_name,
    _sync_meta_brain,
    _upsert_meta_dom,
)
from .sync_metrics import (  # noqa: F401
    _TASK_STATUS_RE,
    _count_blueprints,
    _count_tests,
    _merge_real_metrics,
    _read_task_status,
    recompute_brain_metrics,
)
from .sync_reconcile import (  # noqa: F401
    _collect_reconcile_metrics,
    _ReconcileSnapshot,
    _refresh_project_objective,
    _refresh_workspace_focus,
    _scan_cycle_dirs,
    _snapshot_metrics,
    _sync_meta_dom,
    reconcile_brain,
    reconcile_cycle,
    reconcile_workspace_projects,
)
from .sync_write import _sec_title, _upsert_metrics, sync_brain  # noqa: F401

logger = logging.getLogger(__name__)
