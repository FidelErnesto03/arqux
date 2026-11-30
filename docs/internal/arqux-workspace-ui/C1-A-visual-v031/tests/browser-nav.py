#!/usr/bin/env python3
"""H-001 / H-010 — matriz de navegación del portal vivo.

Recorre los 7 destinos del sidebar, deep-links y el toggle "Proyectos" de
Inicio. Falla (exit 1) si un destino no cambia el hash, si hay más de un
ítem visualmente activo, si el toggle no muestra el inventario o si la
consola emite el warning CSP de frame-ancestors.

Uso:
    python3 tests/browser-nav.py [--url http://127.0.0.1:43100] [--token <tok>]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
TOKEN_FILE = Path('/home/vatrox/workspace/.arqux/serve.token')

NAV = [
    ('Inicio', '#home'),
    ('Mi intervención', '#attention'),
    ('Agentes', '#agents'),
    ('Conocimiento', '#knowledge'),
    ('Trazabilidad', '#trace'),
    ('Gobierno', '#governance'),
    ('Fuentes y confianza', '#sources'),
]
DEEP = ['#attention', '#agents', '#knowledge', '#trace', '#governance',
        '#sources', '#compare', '#issues', '#ajustes']


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='http://127.0.0.1:43100')
    ap.add_argument('--token', default=None)
    args = ap.parse_args()
    token = args.token or (TOKEN_FILE.read_text().strip() if TOKEN_FILE.exists() else '')

    failures: list[str] = []
    console: list[str] = []
    bad: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True)
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}, locale='es-AR')
        page = ctx.new_page()
        page.on('console', lambda m: console.append(m.text) if m.type in ('error', 'assert') else None)
        page.on('pageerror', lambda e: failures.append(f'pageerror: {e}'))
        page.on('response', lambda r: bad.append(f'{r.status} {r.url}') if r.status >= 400 else None)

        page.goto(f'{args.url}/?token={token}', wait_until='domcontentloaded', timeout=60000)
        page.wait_for_timeout(3500)
        # Aterrizar explícitamente en Inicio: el portal restaura la última sesión.
        page.locator('aside .navbtn', has_text='Inicio').first.click(timeout=5000)
        page.wait_for_timeout(900)

        # Frescura (H-003): el badge debe llegar a "Vivo" (hasta 15 s de espera).
        try:
            page.wait_for_function(
                "() => (document.querySelector('#sourceBadge')?.innerText || '').includes('Vivo')",
                timeout=15000,
            )
        except Exception:  # noqa: BLE001
            pass
        badge = (page.locator('#sourceBadge').inner_text() or '').strip()
        if '28 nov' in badge or not badge:
            failures.append(f'frescura: badge inesperado "{badge}"')
        if 'Vivo' not in badge:
            failures.append(f'frescura: se esperaba "Vivo", badge "{badge}"')
        try:
            page.wait_for_selector('#nowtitle', timeout=8000)
        except Exception:  # noqa: BLE001
            failures.append('home: falta bloque "Estado ahora"')
        try:
            page.wait_for_selector('details.glossary', state='attached', timeout=8000)
        except Exception:  # noqa: BLE001
            h1 = page.locator('#inner h1').first.inner_text() if page.locator('#inner h1').count() else '-'
            body = page.locator('#inner').inner_text()
            failures.append(
                f'home: falta glosario (h1={h1!r}, now={page.locator("#nowtitle").count()}, '
                f'gloss={page.locator("details.glossary").count()}, '
                f'texto={"Glosario" in body})'
            )

        # Recorrido del sidebar (H-001): exactamente un ítem activo.
        for label, expected_hash in NAV:
            try:
                page.locator('aside .navbtn', has_text=label).first.click(timeout=5000)
                page.wait_for_timeout(900)
            except Exception as exc:  # noqa: BLE001
                failures.append(f'nav {label}: no clickeable ({exc})')
                continue
            active = page.eval_on_selector_all(
                'aside .navbtn.active',
                'els => els.map(e => (e.innerText || "").trim())',
            )
            if len(active) != 1:
                failures.append(f'nav {label}: {len(active)} activos visibles: {active}')
            if expected_hash not in (page.url or ''):
                failures.append(f'nav {label}: hash esperado {expected_hash}, url {page.url}')

        # Toggle "Proyectos" dentro de Inicio (H-001/H-010).
        page.goto(f'{args.url}/?token={token}#home', wait_until='domcontentloaded')
        page.wait_for_timeout(1800)
        page.locator('aside .navbtn', has_text='Inicio').first.click(timeout=5000)
        page.wait_for_timeout(900)
        try:
            page.locator('.viewbar button[data-view="projects"]').first.click(timeout=5000)
            page.wait_for_timeout(900)
            if not page.locator('.viewbar button[data-view="projects"].active').count():
                failures.append('toggle Proyectos: no quedó activo')
            if 'registros incluidos' not in (page.locator('#inner').inner_text() or ''):
                failures.append('toggle Proyectos: no se ve el inventario')
            active = page.eval_on_selector_all(
                'aside .navbtn.active', 'els => els.length')
            if active != 1:
                failures.append(f'toggle Proyectos: {active} ítems de sidebar activos')
        except Exception as exc:  # noqa: BLE001
            failures.append(f'toggle Proyectos: {exc}')

        # Deep-links: cada hash debe renderizar un título.
        for h in DEEP:
            page.goto(f'{args.url}/?token={token}{h}', wait_until='domcontentloaded')
            page.wait_for_timeout(1200)
            h1 = (page.locator('#inner h1').first.inner_text() or '').strip() if page.locator('#inner h1').count() else ''
            if not h1:
                failures.append(f'deep-link {h}: sin h1')

        # H-007: sin warning CSP frame-ancestors en consola.
        csp = [t for t in console if 'frame-ancestors' in t and 'meta' in t]
        if csp:
            failures.append(f'CSP: warning frame-ancestors en meta ({len(csp)})')

        # AC-04: escenario "Sin token" (contexto limpio, sin cookie).
        c2 = browser.new_context(viewport={'width': 1440, 'height': 900}, locale='es-AR')
        p2 = c2.new_page()
        # Bloquear la redención ambiental: sin cookie/token, el portal debe
        # declarar lectura congelada en vez de inventar una sesión.
        p2.route('**/api/session', lambda route: route.abort())
        p2.goto(args.url + '/', wait_until='domcontentloaded', timeout=60000)
        p2.wait_for_timeout(2500)
        b2 = (p2.locator('#sourceBadge').inner_text() or '').strip()
        if 'Sin token' not in b2 and 'congelada' not in b2:
            failures.append(f'frescura sin token: badge "{b2}"')
        c2.close()

        # AC-04: escenario "Error" (snapshot abortado).
        c3 = browser.new_context(viewport={'width': 1440, 'height': 900}, locale='es-AR')
        p3 = c3.new_page()
        p3.route('**/api/snapshot*', lambda route: route.abort())
        p3.goto(f'{args.url}/?token={token}', wait_until='domcontentloaded', timeout=60000)
        p3.wait_for_timeout(2500)
        b3 = (p3.locator('#sourceBadge').inner_text() or '').strip()
        if 'no disponible' not in b3.lower():
            failures.append(f'frescura error: badge "{b3}"')
        c3.close()

        ctx.close()
        browser.close()

    report = {
        'ok': not failures,
        'failures': failures,
        'console_errors': console[:20],
        'bad_responses': bad[:20],
        'nav_checked': len(NAV),
        'deep_links_checked': len(DEEP),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == '__main__':
    sys.exit(main())
