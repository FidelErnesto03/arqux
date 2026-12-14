"""BLP-004 L-SEC-02 / R-07: no secrets in the repository or its release artifacts.

The secret check is a blocking entrance condition to the release gate, not an
informative report (§7.5): a finding stops the release and is filed as an
incident. BLP-004 §13 declares the scope as "artefactos, logs, corpora e
informe".

Two defects were fixed here on 2026-10-11:

1. **Scope.** The scan only walked `docs/release/**` (3 files) while §13
   declares artifacts, logs, corpora AND the report. Every `.cortex` file,
   `CHANGELOG.md`, `README.md` and all of `src/` were outside it. It now walks
   the whole versioned tree.

2. **Circular evidence.** `test_benchmark_corpus_is_synthetic` used to assert
   that `benchmark-0.9.0.json` said `synthetic: true` and
   `contains_secrets: false` — the artifact certifying its own virtue, which
   is no evidence at all. It now REGENERATES the corpus with the same function
   the benchmark uses, scans the generated text, and checks the report
   describes that corpus.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# The scanner engine lives in scripts/secret_scan.py so the release workflow
# runs the SAME logic over the built artifact (audit R3): one scanner, two
# callers. The test's own EXEMPTIONS entry covers the fact that this file
# still references the shapes it scans.
sys.path.insert(0, str(ROOT / "scripts"))
from secret_scan import (  # noqa: E402
    EXEMPTIONS,
    HIGH_CONFIDENCE,
    SKIP_DIRS,
    TEXT_SUFFIXES,
    _read_if_text,
    _scan_text,
)

SECRET_PATTERNS = HIGH_CONFIDENCE


def _versioned_files() -> list[Path]:
    """Every file git tracks, minus build artefacts and virtualenvs."""
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        # No git (sdist install): fall back to a filesystem walk.
        return [
            p for p in ROOT.rglob("*")
            if p.is_file() and not (SKIP_DIRS & set(p.relative_to(ROOT).parts))
        ]
    files = []
    for raw in out.split("\0"):
        if not raw:
            continue
        rel = Path(raw)
        if SKIP_DIRS & set(rel.parts):
            continue
        files.append(ROOT / rel)
    return files


# ---------------------------------------------------------------------------
# L-SEC-02 — the blocking scan
# ---------------------------------------------------------------------------


def test_no_secrets_anywhere_in_the_versioned_tree() -> None:
    """Every versioned text file, not just docs/release.

    Before 2026-10-11 this walked `docs/release/**` only — 3 files — while
    BLP-004 §13 declares "artefactos, logs, corpora e informe".
    """
    offenders: dict[str, list[str]] = {}
    scanned = 0
    for path in _versioned_files():
        rel = path.relative_to(ROOT).as_posix()
        if rel in EXEMPTIONS:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = _read_if_text(path)
        if text is None:
            continue
        scanned += 1
        hits = _scan_text(text)
        if hits:
            offenders[rel] = hits

    assert scanned > 100, (
        f"the scan only reached {scanned} files — the tree walk is broken, "
        f"and a scan that inspects nothing reports nothing"
    )
    assert not offenders, (
        f"L-SEC-02 violation — release stopped. {len(offenders)} file(s) "
        f"carry credential-shaped strings: {offenders}"
    )


def test_every_exemption_states_a_reason() -> None:
    """An exemption without a stated reason is a hole in the blocking gate."""
    for path, reason in EXEMPTIONS.items():
        assert reason and len(reason.strip()) > 20, (
            f"exemption for {path} needs a real justification"
        )
        assert (ROOT / path).is_file(), (
            f"exemption for {path} is stale: the file no longer exists, so the "
            f"allowlist is hiding nothing and hiding future risk"
        )


def test_the_scanner_actually_catches_a_planted_secret() -> None:
    """Guard the guard: a scanner that finds nothing must be proven capable.

    A blocking secret control is only worth its cost if a positive control
    proves it fires. This plants one of each shape in memory and asserts the
    scanner reports it, and plants the shapes that caused the six false
    positives to assert it stays quiet on them.
    """
    must_fire = {
        "github token": "token = 'ghp_" + "a" * 30,
        "private key": "-----BEGIN RSA PRIVATE KEY-----",
        "aws key": "AKIA" + "B" * 16,
        "openai key": "sk-" + "z" * 24,
        "hardcoded password": 'password = "correct-horse-battery"',
        "hardcoded api key": 'api_key = "abcd1234efgh5678"',
    }
    for label, sample in must_fire.items():
        assert _scan_text(sample), f"the scanner missed a {label}: {sample[:40]!r}"

    must_not_fire = {
        "type annotation": "api_key: str = \"\"",
        "env lookup": 'secret = os.environ.get("ARQUX_AGENT_SECRET", "")',
        "doc placeholder": "export ARQUX_AGENT_SECRET=<hex-secret>",
        "placeholder value": 'secret = "..."',
        "indirect config": 'api_key=str(options.get("api_key") or _env("K"))',
    }
    for label, sample in must_not_fire.items():
        assert not _scan_text(sample), (
            f"the scanner flagged correct code ({label}): {sample[:50]!r}. "
            f"A blocking control that cries wolf gets disabled."
        )


_INTERNAL_RELEASE = ROOT.parent / "ARQUX-internal" / "ops" / "release"

requires_internal_release = pytest.mark.skipif(
    not _INTERNAL_RELEASE.is_dir(),
    reason="ARQUX-internal tree not present (internal evidence is not published)",
)


@requires_internal_release
def test_release_artifacts_carry_no_secrets() -> None:
    """The original, narrower check, kept so the declared artifacts are
    explicitly covered even if the tree walk is ever narrowed again."""
    release_dir = _INTERNAL_RELEASE
    assert release_dir.is_dir(), "no release artifacts found to scan"
    files = [p for p in release_dir.rglob("*") if p.suffix in {".json", ".md", ".txt"}]
    assert files, "no release artifacts found to scan"
    offenders: dict[str, list[str]] = {}
    for path in files:
        hits = _scan_text(path.read_text(encoding="utf-8", errors="replace"))
        if hits:
            offenders[path.name] = hits
    assert not offenders, f"L-SEC-02 violation — release stopped: {offenders}"


# ---------------------------------------------------------------------------
# L-SEC-02 — the benchmark corpus, verified instead of self-declared
# ---------------------------------------------------------------------------


def test_benchmark_corpus_is_synthetic_and_secret_free() -> None:
    """Regenerate the corpus and scan IT — do not trust the report's flags.

    The previous version asserted that `benchmark-0.9.0.json` declared
    `synthetic: true` and `contains_secrets: false`, which proves only that
    someone wrote those words in a JSON file.
    """
    from tests.benchmarks.test_memory_benchmark import _synthetic_cortex

    records = 200
    corpus = _synthetic_cortex(records)

    hits = _scan_text(corpus)
    assert not hits, (
        f"the generated benchmark corpus carries credential-shaped strings: {hits}"
    )
    # Synthetic means every record line follows the generated template: no
    # free text that could have been pasted in from a real document.
    body = [ln for ln in corpus.splitlines() if ln.startswith("KNW:rec")]
    assert len(body) == records, (
        f"the corpus claims {records} records but generated {len(body)}"
    )
    for line in body:
        assert "synthetic memory" in line, (
            f"a corpus record is not template-generated: {line[:80]}"
        )


def test_benchmark_report_describes_the_corpus_it_measured() -> None:
    """The report must agree with the corpus the benchmark actually builds."""
    from tests.benchmarks.test_memory_benchmark import _synthetic_cortex

    report_path = _INTERNAL_RELEASE / "benchmark-0.9.0.json"
    if not report_path.is_file():
        pytest.skip("ARQUX-internal tree not present")
    data = json.loads(report_path.read_text(encoding="utf-8"))
    corpus_meta = data["corpus"]

    generated = _synthetic_cortex(int(corpus_meta["records"]))
    assert len([ln for ln in generated.splitlines() if ln.startswith("KNW:rec")]) == (
        corpus_meta["records"]
    ), "the report's record count does not match what the generator produces"

    assert corpus_meta["synthetic"] is True
    assert corpus_meta["contains_secrets"] is False
    # A content hash of the generator's output would make the report falsifiable
    # outright; until one is published, at least require the declared file name
    # to match what the benchmark writes.
    assert corpus_meta["file"] == "synthetic.cortex"
