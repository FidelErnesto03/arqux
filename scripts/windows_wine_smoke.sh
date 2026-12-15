#!/usr/bin/env bash
# Local native-Windows smoke for ArqUX using Bottles (Wine) on a Linux host.
#
# Standard for future Windows checks without a Windows runner:
#   - uses the Bottles flatpak (com.usebottles.bottles) and a dedicated bottle
#     (default: WArqUX) with the soda runner;
#   - installs the embedded Windows Python (+ pip) into the bottle drive_c;
#   - builds the current repo wheel with uv and installs it in that Python;
#   - copies a snapshot of src/tests/pyproject/README into C:\warqx\repo;
#   - runs the inner smoke (scripts/windows_wine_smoke_inner.py) inside Wine:
#       * import + real flags (_HAS_MSVCRT=True, _HAS_FCNTL=False)
#       * arqux init -> project.init -> cycle.create -> brain entry.add/verify
#       * real cross-process msvcrt locking (parent must time out while child holds)
#       * pytest Windows selection (4 files, same as CI windows-smoke)
#     and requires the sentinel WARQX_WINDOWS_SMOKE_PASS.
#
# Usage:
#   bash scripts/windows_wine_smoke.sh
#
# Env overrides:
#   ARQUX_WINE_BOTTLE   bottle name (default: WArqUX)
#   ARQUX_WINE_RUNNER   Bottles runner (default: soda-11.0-10)
#   ARQUX_WINE_PYVER    embeddable Python version (default: 3.12.10)
#   ARQUX_WINE_CACHE    host cache for python zip/get-pip (default: ~/.cache/warqx-wine)
#   BOTTLES_DATA        Bottles data dir (default: ~/.var/app/com.usebottles.bottles/data/bottles)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

BOTTLES_DATA="${BOTTLES_DATA:-$HOME/.var/app/com.usebottles.bottles/data/bottles}"
BOTTLE="${ARQUX_WINE_BOTTLE:-WArqUX}"
RUNNER="${ARQUX_WINE_RUNNER:-soda-11.0-10}"
PYVER="${ARQUX_WINE_PYVER:-3.12.10}"
CACHE="${ARQUX_WINE_CACHE:-$HOME/.cache/warqx-wine}"
BOTTLE_DIR="$BOTTLES_DATA/bottles/$BOTTLE"
FLATPAK_APP="com.usebottles.bottles"

log() { printf '[warqx-wine] %s\n' "$*"; }

if ! command -v flatpak >/dev/null 2>&1; then
  echo "flatpak not found — install Bottles (com.usebottles.bottles) first" >&2
  exit 1
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found — required to build the arqux wheel" >&2
  exit 1
fi

bottles() { flatpak run --command=bottles-cli "$FLATPAK_APP" "$@"; }

# Run a command inside the bottle and stream filtered output (Wine noise removed).
# Returns the Bottles CLI exit code.
run_win() {
  local cmd="$1"
  local out
  set +e
  out="$(bottles shell -b "$BOTTLE" -i "$cmd" 2>&1)"
  local rc=$?
  set -e
  printf '%s\n' "$out" | grep -vE 'use_lsteamclient|^[0-9a-f]{4}:(err|fixme|warn):|Catalog |wineserver|^stdout decoding failed$' || true
  return $rc
}

# --- 1. Ensure the dedicated bottle exists ---------------------------------
if [ ! -f "$BOTTLE_DIR/bottle.yml" ]; then
  log "creating bottle '$BOTTLE' (runner $RUNNER)..."
  bottles new --bottle-name "$BOTTLE" --environment application --arch win64 --runner "$RUNNER" >/dev/null
fi
log "bottle: $BOTTLE_DIR ($BOTTLE / $RUNNER)"

# --- 2. Cache embeddable Windows Python + get-pip ---------------------------
mkdir -p "$CACHE"
ZIP="$CACHE/python-$PYVER-embed-amd64.zip"
GETPIP="$CACHE/get-pip.py"
if [ ! -f "$ZIP" ]; then
  log "downloading Python $PYVER embeddable..."
  curl -fsSL -o "$ZIP" "https://www.python.org/ftp/python/$PYVER/python-$PYVER-embed-amd64.zip"
fi
if [ ! -f "$GETPIP" ]; then
  log "downloading get-pip.py..."
  curl -fsSL -o "$GETPIP" https://bootstrap.pypa.io/get-pip.py
fi

# --- 3. Install embeddable Python into the bottle (idempotent) --------------
WIN_WARQX="$BOTTLE_DIR/drive_c/warqx"
if [ ! -f "$BOTTLE_DIR/drive_c/Python312/python.exe" ]; then
  log "installing Windows Python $PYVER into bottle..."
  mkdir -p "$BOTTLE_DIR/drive_c/Python312" "$WIN_WARQX"
  unzip -q -o "$ZIP" -d "$BOTTLE_DIR/drive_c/Python312"
  cp "$GETPIP" "$WIN_WARQX/get-pip.py"
  for pth in "$BOTTLE_DIR/drive_c/Python312"/python3*._pth; do
    [ -f "$pth" ] || continue
    sed -i 's/^#import site/import site/' "$pth"
  done
  run_win "C:/Python312/python.exe C:/warqx/get-pip.py"
else
  log "Windows Python already present in bottle"
fi

# --- 4. Build the current repo wheel and stage files into the bottle --------
TMP_DIST="$(mktemp -d)"
trap 'rm -rf "$TMP_DIST"' EXIT
log "building arqux wheel from $REPO_ROOT..."
(cd "$REPO_ROOT" && uv build --wheel --out-dir "$TMP_DIST" >/dev/null)
WHL="$(ls "$TMP_DIST"/arqux-*.whl | head -1)"
WHL_NAME="$(basename "$WHL")"
mkdir -p "$WIN_WARQX"
cp "$WHL" "$WIN_WARQX/$WHL_NAME"

SNAP="$WIN_WARQX/repo"
rm -rf "$SNAP"
mkdir -p "$SNAP"
tar -C "$REPO_ROOT" \
  --exclude=.git --exclude=.arqux --exclude=.venv --exclude=.venv-voice \
  --exclude=__pycache__ --exclude=.pytest_cache --exclude=.coverage \
  --exclude=build --exclude=dist \
  -cf - src tests pyproject.toml README.md | tar -C "$SNAP" -xf -
cp "$SCRIPT_DIR/windows_wine_smoke_inner.py" "$WIN_WARQX/smoke.py"
log "staged wheel + repo snapshot into bottle"

# --- 5. Install dependencies once, then refresh the arqux wheel each run ----
DEPS_MARK="$WIN_WARQX/.deps-ok-$PYVER"
if [ ! -f "$DEPS_MARK" ]; then
  log "installing arqux + pytest into bottle Python (first run)..."
  run_win "C:/Python312/python.exe -m pip install --no-cache-dir -q C:/warqx/$WHL_NAME pytest pytest-asyncio"
  touch "$DEPS_MARK"
fi
log "refreshing arqux wheel..."
run_win "C:/Python312/python.exe -m pip install --no-cache-dir -q --force-reinstall --no-deps C:/warqx/$WHL_NAME"

# --- 6. Run the inner smoke and require the sentinel ------------------------
log "running Windows smoke inside '$BOTTLE'..."
SMOKE_OUT="$(mktemp)"
set +e
run_win "C:/Python312/python.exe C:/warqx/smoke.py" | tee "$SMOKE_OUT"
SMOKE_RC=${PIPESTATUS[0]}
set -e
if [ "$SMOKE_RC" -ne 0 ] || ! grep -q "WARQX_WINDOWS_SMOKE_PASS" "$SMOKE_OUT"; then
  rm -f "$SMOKE_OUT"
  echo "[warqx-wine] FAIL (rc=$SMOKE_RC)" >&2
  exit 1
fi
rm -f "$SMOKE_OUT"
log "PASS — native-Windows smoke green in bottle '$BOTTLE'"
