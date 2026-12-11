#!/usr/bin/env python3
"""Gate repetible de consistencia UI contra el portal vivo.

Cubre los pendientes 3 y 5 del issue
2026-12-09-pendientes-de-verificacion-de-consistencia-ui-da:

* selector de ciclo == botones del track == ``cycle.list`` para todos los
  proyectos (IDs completos, sin duplicados, todos visibles, sin solape);
* una muestra fija de BLPs largas: el panel contiene al lector, el lector no
  desborda horizontalmente, la toolbar pertenece a la misma superficie, no hay
  ancestro que recorte (max-height/overflow) ni solape TOC↔lector al hacer zoom.

Uso:
    python3 tests/browser-ui-consistency.py [--url http://127.0.0.1:43100]
                                            [--token <tok>] [--json-out <p>]

Salida JSON y exit 1 si algo falla. Solo lectura: navega y consulta la API.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

TOKEN_FILE = Path("/home/vatrox/workspace/.arqux/serve.token")
LONG_BLPS = [
    ("ARQUX", "CYCLE-20", "BLP-009"),
    ("ENVX_MCP", "CYCLE-03", "BLP-001"),
]
_NAV = 0


def _url(base: str, token: str, fragment: str) -> str:
    """Unique URL per navigation: a hash-only change does not reload the SPA,
    which would leave the previous page visible while the gate measures it."""
    global _NAV
    _NAV += 1
    return (
        f"{base}/?token={urllib.parse.quote(token)}&nav={_NAV}"
        f"#{fragment}"
    )


def api(base: str, token: str, tool: str, **params: object) -> object:
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    url = f"{base}/api/{tool}" + (f"?{query}" if query else "")
    request = urllib.request.Request(url, headers={"X-Arqux-Token": token})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("ok") is not True:
        raise RuntimeError(f"{tool}: {payload.get('error')}")
    return payload["data"]


def _track_rects(page) -> dict:
    return page.evaluate(
        """() => {
            const track = document.querySelector('.cycletrack');
            if (!track) return {error: 'missing-track'};
            const tr = track.getBoundingClientRect();
            const buttons = [...track.querySelectorAll('button[data-cycle-pick]')].map(b => {
                const r = b.getBoundingClientRect();
                return {id: b.dataset.cyclePick, left: r.left, right: r.right,
                        top: r.top, bottom: r.bottom, width: r.width, height: r.height};
            });
            return {track: {left: tr.left, right: tr.right, top: tr.top, bottom: tr.bottom},
                    buttons};
        }"""
    )


def check_project(page, base: str, token: str, project: dict, failures: list) -> int:
    name = project["id"]
    relpath = project.get("relpath") or name
    try:
        expected = api(base, token, "cycle_list", path=relpath).get("cycles") or []
    except Exception as exc:  # noqa: BLE001
        failures.append(f"{name}: cycle_list no disponible ({exc})")
        return 0

    url = _url(base, token, f"p:{urllib.parse.quote(name)}")
    for attempt in range(2):
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_selector(".cycle-picker", timeout=20000)
            # El detalle vivo de ciclos se carga después del primer render.
            page.wait_for_function(
                "(n) => document.querySelectorAll('#cycleSel option').length === n",
                arg=len(expected),
                timeout=15000,
            )
            page.wait_for_timeout(300)
            break
        except Exception:  # noqa: BLE001
            if attempt == 0:
                url = _url(base, token, f"p:{urllib.parse.quote(name)}")
                continue
            failures.append(f"{name}: no se abrió el detalle del proyecto o sus ciclos")
            return 0

    options = page.eval_on_selector_all(
        "#cycleSel option", "els => els.map(e => e.value)"
    )
    picks = page.eval_on_selector_all(
        ".cycletrack button[data-cycle-pick]", "els => els.map(e => e.dataset.cyclePick)"
    )

    if options != expected:
        failures.append(
            f"{name}: selector {options} != cycle.list {expected}"
        )
    if picks != expected:
        failures.append(f"{name}: track {picks} != cycle.list {expected}")
    if len(set(options)) != len(options):
        failures.append(f"{name}: IDs duplicados en el selector")
    if len(set(picks)) != len(picks):
        failures.append(f"{name}: IDs duplicados en el track")

    badge = (
        page.locator(".cycle-picker span.tiny.muted").last.inner_text() or ""
    ).strip()
    if expected and str(len(expected)) not in badge:
        failures.append(f"{name}: contador del selector {badge!r} no declara {len(expected)}")

    if picks:
        measured = _track_rects(page)
        if "error" in measured:
            failures.append(f"{name}: {measured['error']}")
        else:
            track = measured["track"]
            ordered = sorted(measured["buttons"], key=lambda b: (round(b["top"]), b["left"]))
            previous = None
            for button in ordered:
                same_row = previous is not None and abs(previous["top"] - button["top"]) < 2
                if button["width"] <= 0 or button["height"] <= 0:
                    failures.append(f"{name}/{button['id']}: botón no visible")
                if (
                    button["left"] < track["left"] - 1
                    or button["right"] > track["right"] + 1
                    or button["top"] < track["top"] - 1
                    or button["bottom"] > track["bottom"] + 1
                ):
                    failures.append(f"{name}/{button['id']}: botón fuera del track")
                if same_row and previous["right"] > button["left"] + 0.5:
                    failures.append(
                        f"{name}: solape {previous['id']}↔{button['id']}"
                    )
                previous = button
    return len(expected)


def _reader_metrics(page) -> dict:
    return page.evaluate(
        """() => {
            const panel = document.querySelector('.md-panel');
            const reader = document.querySelector('.md-reader');
            if (!panel || !reader) return {error: 'missing-reader'};
            const pr = panel.getBoundingClientRect();
            const rr = reader.getBoundingClientRect();
            const tools = document.querySelector('.md-tools');
            const tr = tools ? tools.getBoundingClientRect() : null;
            const toc = document.querySelector('.md-toc');
            const layout = document.querySelector('.md-layout');
            const tocVisible = toc && layout && layout.classList.contains('has-toc')
                && !layout.classList.contains('toc-collapsed');
            const clipped = [];
            let node = reader;
            while (node) {
                const cs = getComputedStyle(node);
                const mh = cs.maxHeight;
                if (mh && mh !== 'none' && mh !== '0px'
                    && !node.classList.contains('md-toc-body')) {
                    clipped.push(`${node.className || node.tagName}:max-height=${mh}`);
                }
                if (['hidden', 'clip'].includes(cs.overflow)
                    || ['hidden', 'clip'].includes(cs.overflowY)) {
                    clipped.push(`${node.className || node.tagName}:overflow=${cs.overflow}/${cs.overflowY}`);
                }
                if (node === panel) break;
                node = node.parentElement;
            }
            return {
                panel: {top: pr.top, right: pr.right, bottom: pr.bottom, left: pr.left},
                reader: {top: rr.top, right: rr.right, bottom: rr.bottom, left: rr.left,
                         scrollWidth: reader.scrollWidth, clientWidth: reader.clientWidth},
                tools: tr ? {top: tr.top, right: tr.right, bottom: tr.bottom, left: tr.left,
                             inside: tools.closest('.md-panel') === panel} : null,
                toc: tocVisible && toc ? {right: toc.getBoundingClientRect().right} : null,
                clipped,
            };
        }"""
    )


def check_long_blp(page, base: str, token: str, project: str, cycle: str,
                   blp: str, failures: list) -> None:
    label = f"{project}/{cycle}/{blp}"
    url = _url(
        base,
        token,
        f"blp:{urllib.parse.quote(project)}/{urllib.parse.quote(cycle)}/{urllib.parse.quote(blp)}",
    )
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_function(
            "() => !!document.querySelector('.md-panel .md-reader') "
            "|| !!document.querySelector('[data-drill]') "
            "|| !!document.querySelector('[data-view=\"content\"]')",
            timeout=20000,
        )
        # La ficha del BLP abre en Resumen; "Contenido" monta el lector.
        if not page.locator(".md-panel .md-reader").count() and page.locator('[data-view="content"]').count():
            page.locator('[data-view="content"]').first.click(timeout=5000)
        # Un deep-link frío sin detalle cargado ofrece "Cargar proyecto".
        elif not page.locator(".md-panel .md-reader").count():
            drill = page.locator('[data-drill]:not([disabled])')
            if drill.count() and drill.first.is_visible():
                drill.first.click(timeout=5000)
                page.wait_for_timeout(800)
                if page.locator('[data-view="content"]').count():
                    page.locator('[data-view="content"]').first.click(timeout=5000)
        page.wait_for_selector(".md-panel .md-reader", timeout=25000)
        page.wait_for_timeout(1200)
    except Exception as exc:  # noqa: BLE001
        h1 = page.locator("#inner h1").first.inner_text() if page.locator("#inner h1").count() else "-"
        failures.append(
            f"{label}: lector no disponible (h1={h1!r}, reader={page.locator('.md-reader').count()}, "
            f"content={page.locator('[data-view=content]').count()}, drill={page.locator('[data-drill]').count()}, err={exc})"
        )
        return

    def validate(stage: str) -> None:
        metrics = _reader_metrics(page)
        if "error" in metrics:
            failures.append(f"{label}/{stage}: {metrics['error']}")
            return
        panel, reader = metrics["panel"], metrics["reader"]
        if panel["bottom"] < reader["bottom"] - 1:
            failures.append(f"{label}/{stage}: panel corta el lector")
        if reader["scrollWidth"] > reader["clientWidth"] + 2:
            failures.append(
                f"{label}/{stage}: overflow horizontal "
                f"{reader['scrollWidth']}>{reader['clientWidth']}"
            )
        tools = metrics["tools"]
        if not tools:
            failures.append(f"{label}/{stage}: falta toolbar")
        elif not tools["inside"] or tools["top"] < panel["top"] - 1 or tools["right"] > panel["right"] + 1:
            failures.append(f"{label}/{stage}: toolbar fuera de la superficie")
        if metrics["clipped"]:
            failures.append(f"{label}/{stage}: recorte {metrics['clipped'][:3]}")
        if metrics["toc"] and metrics["toc"]["right"] > reader["left"] + 1:
            failures.append(f"{label}/{stage}: solape TOC↔lector")

    validate("base")

    try:
        for _ in range(3):
            page.locator('[data-act="md-zoom-in"]').first.click(timeout=5000)
            page.wait_for_timeout(150)
        validate("zoom")
        page.locator('[data-act="md-zoom-reset"]').first.click(timeout=5000)
    except Exception as exc:  # noqa: BLE001
        failures.append(f"{label}: no se pudo probar el zoom ({exc})")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:43100")
    parser.add_argument("--token", default=None)
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--blps-only", action="store_true", help="Solo la muestra de BLPs largas")
    args = parser.parse_args()
    token = args.token or (TOKEN_FILE.read_text().strip() if TOKEN_FILE.exists() else "")
    if not token:
        print("sin token: pasá --token o verificá .arqux/serve.token", file=sys.stderr)
        return 2

    failures: list[str] = []
    console_errors: list[str] = []
    projects_checked = 0
    cycles_checked = 0

    try:
        snapshot = api(args.url, token, "snapshot")
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "failures": [f"snapshot: {exc}"]}, ensure_ascii=False, indent=2))
        return 1

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, locale="es-AR")
        page = context.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: failures.append(f"pageerror: {e}"))

        for project in ([] if args.blps_only else snapshot.get("projects") or []):
            projects_checked += 1
            cycles_checked += check_project(page, args.url, token, project, failures)

        for project, cycle, blp in LONG_BLPS:
            check_long_blp(page, args.url, token, project, cycle, blp, failures)

        context.close()
        browser.close()

    report = {
        "ok": not failures,
        "projects_checked": projects_checked,
        "cycles_checked": cycles_checked,
        "long_blps_checked": len(LONG_BLPS),
        "failures": failures,
        "console_errors": console_errors[:20],
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
