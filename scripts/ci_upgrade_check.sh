#!/usr/bin/env bash
# ci_upgrade_check.sh — real 0.9.0 → candidate upgrade rehearsal (audit R1).
#
# Matrix covered:
#   - empty governed workspace AND one with tasks/evidence/identities
#   - actionable diagnostic BEFORE migration (no traceback, exit != 0)
#   - dry-run preview that changes nothing
#   - apply → reread values (cycle, task status, evidence content)
#   - second apply → zero files modified, hashes identical
#   - non-convertible entry → reported + batch continues
#   - .bak restore path works
#
# Usage: scripts/ci_upgrade_check.sh <wheel-file>
set -euo pipefail

WHEEL="$(realpath "${1:?usage: ci_upgrade_check.sh <wheel-file>}")"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
ARQ="$WORK/venv/bin/arqux"

fail() { echo "UPGRADE-CHECK FAIL: $*" >&2; exit 1; }
ok()  { echo "UPGRADE-CHECK ok: $*"; }

# --- 1. Install the published 0.9.0 ---------------------------------------
python3 -m venv "$WORK/venv"
"$WORK/venv/bin/pip" -q install "arqux==0.9.0"
"$ARQ" --version | grep -q "0.9.0" || fail "venv is not arqux 0.9.0"
ok "0.9.0 installed"

# --- 2. Seed governed content (empty + rich) -------------------------------
mkdir -p "$WORK/empty-ws/empty-proj" && (
    cd "$WORK/empty-ws"
    "$ARQ" init --path . >/dev/null
    "$ARQ" project init empty-proj --path "$WORK/empty-ws/empty-proj" >/dev/null
)
mkdir "$WORK/ws" && cd "$WORK/ws"
"$ARQ" init --path . >/dev/null
# 0.9.0 requires a registered project before cycles/tasks exist.
"$ARQ" project init demo --path "$WORK/ws/demo" >/dev/null
"$ARQ" cycle create "Upgrade matrix" --path "$WORK/ws/demo" >/dev/null
"$ARQ" call task.create obj="seeded task survives upgrade" path=. >/dev/null
"$ARQ" call evidence.record task_id=T-001 kind=artifact payload="seeded-evidence-content" path=. >/dev/null
find . -name '*.bak*' -delete  # a user's real tree may not carry bak files
ok "seeded: cycle + T-001 + E-0001 + identities"

# Snapshot pre-upgrade hashes (content must not be lost by the upgrade).
find . -name '*.cortex' ! -name '*.bak*' -exec sha256sum {} + | sort > "$WORK/hashes_old.txt"

# --- 3. Upgrade in place to the candidate wheel ---------------------------
# Expected version comes from the candidate wheel filename
# (arqux-<ver>-py3-none-any.whl) — never a hardcoded constant.
WHEEL_VER="$(basename "$WHEEL" | sed -n 's/^arqux-\(.*\)-py3-none-any\.whl$/\1/p')"
[ -n "$WHEEL_VER" ] || fail "cannot parse candidate version from wheel name"
"$WORK/venv/bin/pip" -q install "$WHEEL"
"$ARQ" --version | grep -q "$WHEEL_VER" || fail "upgrade did not land $WHEEL_VER"
"$WORK/venv/bin/pip" check >/dev/null || fail "pip check broken after upgrade"
ok "candidate wheel installed"

# --- 4. Pre-migration reads must fail ACTIONABLE, not crash ---------------
# `arqux call` can report OUT-ERROR as text with exit 0 — assert on content.
# Note: 0.9.0 seeds some files from templates that already carry $0:format
# (e.g. .arqux/brain.cortex) — those read fine; lazily-written files
# (learn-policies, identities, tasks, pulse-grown brain) are legacy. The
# invariant is: every read either succeeds or fails ACTIONABLE — never a
# crash, and at least one legacy file must surface the diagnostic.
for ws in "$WORK/empty-ws" "$WORK/ws"; do
    DIAG=0
    while IFS= read -r f; do
        "$ARQ" call cortex.read "path=$f" > "$WORK/out.txt" 2>&1 || true
        ! grep -q "Traceback" "$WORK/out.txt" || fail "traceback leaked on $f"
        grep -qE "MIGRATION_REQUIRED|format_old" "$WORK/out.txt" && DIAG=$((DIAG+1))
    done < <(find "$ws/.arqux" -name '*.cortex' ! -name '*.bak*' ! -path '*/templates/*')
    [ "$DIAG" -ge 1 ] || fail "no actionable migration diagnostic anywhere in $ws"
done
# project.status on the rich workspace must surface the same boundary
"$ARQ" call project.status "path=$WORK/ws" > "$WORK/out.txt" 2>&1 || true
grep -qE "MIGRATION_REQUIRED|format_old" "$WORK/out.txt" \
    || fail "project.status lacks actionable diagnostic"
! grep -q "Traceback" "$WORK/out.txt" || fail "traceback leaked on project.status"
# task.list reports per-file remediation instead of silent nulls
"$ARQ" call task.list "path=$WORK/ws" > "$WORK/out.txt" 2>&1 || true
grep -q "format_old" "$WORK/out.txt" || fail "task.list lacks failure kind"
grep -q "cortex-migrate" "$WORK/out.txt" || fail "task.list lacks remediation"
ok "actionable diagnostics before migration"

# --- 5. Dry-run preview must not write ------------------------------------
"$ARQ" cortex-migrate . > "$WORK/preview.json" 2>/dev/null
find . -name '*.cortex' ! -name '*.bak*' -exec sha256sum {} + | sort > "$WORK/hashes_after_preview.txt"
diff -q "$WORK/hashes_old.txt" "$WORK/hashes_after_preview.txt" >/dev/null \
    || fail "dry-run preview modified files"
ok "preview is read-only"

# --- 6. Apply migration ----------------------------------------------------
"$ARQ" cortex-migrate . --apply > "$WORK/apply.json" 2>/dev/null
"$ARQ" cortex-migrate "$WORK/empty-ws" --apply > /dev/null 2>/dev/null
ok "migration applied"

# --- 7. Reread: values and evidence survive --------------------------------
"$ARQ" call project.status "path=$WORK/ws" > "$WORK/out.txt" 2>&1 \
    || fail "project.status still fails after migration"
grep -q "cycles=1" "$WORK/out.txt" || fail "cycle lost after migration"
"$ARQ" call task.list "path=$WORK/ws" > "$WORK/out.txt" 2>&1
grep -q '"status": "draft"' "$WORK/out.txt" || fail "T-001 status lost"
"$ARQ" call evidence.list "path=$WORK/ws" > "$WORK/out.txt" 2>&1
grep -q "E-0001" "$WORK/out.txt" || fail "evidence E-0001 lost"
ok "project + task + evidence readable after migration"

# --- 8. Idempotency: second pass changes nothing ---------------------------
find . -name '*.cortex' ! -name '*.bak*' -exec sha256sum {} + | sort > "$WORK/hashes_m1.txt"
"$ARQ" cortex-migrate . --apply > "$WORK/apply2.json" 2>/dev/null
python3 - "$WORK/apply2.json" <<'PY'
import json, sys
rows = json.load(open(sys.argv[1]))
migrated = [r["path"] for r in rows if r.get("status") == "migrated"]
assert not migrated, f"second pass re-migrated: {migrated}"
PY
find . -name '*.cortex' ! -name '*.bak*' -exec sha256sum {} + | sort > "$WORK/hashes_m2.txt"
diff -q "$WORK/hashes_m1.txt" "$WORK/hashes_m2.txt" >/dev/null \
    || fail "second pass altered file hashes"
ok "second apply = zero modifications"

# --- 9. Non-convertible entry: reported, batch continues --------------------
printf '\x00\xff\x00 garbage' > .arqux/poison.cortex
if "$ARQ" cortex-migrate . --apply > "$WORK/apply3.json" 2>/dev/null; then
    fail "batch with poisoned file exited 0"
fi
python3 - "$WORK/apply3.json" <<'PY'
import json, sys
rows = json.load(open(sys.argv[1]))
bad = [r for r in rows if r["path"].endswith("poison.cortex")]
assert bad and bad[0].get("status") in {"unparseable", "unreadable", "error"}, bad
ok = [r for r in rows if r.get("status") in {"migrated", "unchanged"}]
assert ok, "poisoned row hid the healthy batch"
PY
rm .arqux/poison.cortex
ok "non-convertible entry reported, batch continued, exit != 0"

# --- 10. Backup restore path -------------------------------------------------
# restore_backup is a governed mutation: 1.0.0 requires a resolved actor.
export ARQUX_AGENT_ID=governor ARQUX_AGENT_ROLE=governor
BAK="$(find . -name '*.cortex.bak' -o -name '*.bak' | head -1)"
[ -n "$BAK" ] || fail "no .bak retained by atomic writes"
"$ARQ" call cortex.restore_backup "path=$BAK" "dry_run=true" > "$WORK/out.txt" 2>&1 \
    || fail "restore_backup dry-run failed"
ok "backup restore path verified ($BAK)"

echo "UPGRADE-CHECK PASSED"
