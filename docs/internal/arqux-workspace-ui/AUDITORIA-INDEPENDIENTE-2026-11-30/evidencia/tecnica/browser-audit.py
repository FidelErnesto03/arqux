import json, os, time, traceback, base64
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path('/home/vatrox/workspace/ARQUX/docs/internal/arqux-workspace-ui/AUDITORIA-INDEPENDIENTE-2026-11-30/evidencia')
SHOTS = OUT/'screenshots'
SHOTS.mkdir(parents=True, exist_ok=True)
TOKEN = open('/home/vatrox/workspace/.arqux/serve.token').read().strip()
BASE = f'http://127.0.0.1:43100/?token={TOKEN}'

results = {'console_errors': [], 'page_errors': [], 'requests_failed': [], 'steps': []}

def snap(page, name, full=True):
    p = SHOTS/f'{name}.png'
    page.screenshot(path=str(p), full_page=full)
    return str(p.name)

def info(page, label):
    data = page.evaluate('''() => {
      const q = s => Array.from(document.querySelectorAll(s));
      const visible = el => { const r=el.getBoundingClientRect(); const st=getComputedStyle(el); return r.width>0&&r.height>0&&st.visibility!=='hidden'&&st.display!=='none'; };
      return {
        title: document.title,
        url: location.href,
        h1: q('h1,h2').slice(0,8).map(e=>({tag:e.tagName,text:e.innerText.trim().slice(0,120),visible:visible(e)})),
        nav: q('nav a, nav button, [role="navigation"] a, [role="navigation"] button').slice(0,60).map(e=>({text:e.innerText.trim().slice(0,80),aria:e.getAttribute('aria-label'),href:e.getAttribute('href'),disabled:e.disabled,visible:visible(e)})),
        buttons: q('button').slice(0,60).map(e=>({text:e.innerText.trim().slice(0,80),aria:e.getAttribute('aria-label'),disabled:e.disabled,visible:visible(e)})),
        landmarks: q('main,nav,header,footer,aside,[role="main"],[role="banner"],[role="contentinfo"],[role="complementary"]').map(e=>({tag:e.tagName,role:e.getAttribute('role'),id:e.id,aria:e.getAttribute('aria-label'),visible:visible(e)})),
        imgs_no_alt: q('img:not([alt])').length,
        inputs_no_label: q('input,select,textarea').filter(e=>{const id=e.id; const hasLabel=id && document.querySelector(`label[for="${id}"]`); const aria=e.getAttribute('aria-label')||e.getAttribute('aria-labelledby'); return !hasLabel && !aria && visible(e);}).map(e=>({tag:e.tagName,type:e.type,name:e.name,id:e.id,placeholder:e.placeholder})),
        focusable: q('a[href],button,input,select,textarea,[tabindex]').filter(visible).length,
        text: document.body.innerText.slice(0,4000)
      };
    }''')
    data['label'] = label
    return data

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True)
    context = browser.new_context(viewport={'width':1440,'height':900}, locale='es-AR')
    page = context.new_page()
    page.on('console', lambda msg: results['console_errors'].append({'type':msg.type,'text':msg.text}) if msg.type in ('error','assert') else None)
    page.on('pageerror', lambda err: results['page_errors'].append(str(err)))
    page.on('requestfailed', lambda r: results['requests_failed'].append({'url':r.url,'failure':str(r.failure)}))

    page.goto(BASE, wait_until='domcontentloaded', timeout=60000)
    page.wait_for_timeout(3500)
    results['steps'].append({'name':'home-loaded','shot':snap(page,'01-home-desktop'),'info':info(page,'home')})

    # scroll home
    page.mouse.wheel(0, 1200); page.wait_for_timeout(600)
    results['steps'].append({'name':'home-scroll','shot':snap(page,'02-home-scroll')})

    # try nav items
    nav_texts = page.evaluate('''() => Array.from(document.querySelectorAll('nav button, nav a, [role="navigation"] button, [role="navigation"] a')).map(e=>({text:e.innerText.trim(), aria:e.getAttribute('aria-label')||'', visible: !!(e.offsetWidth||e.offsetHeight)})).filter(x=>x.visible && x.text)''')
    results['nav_texts'] = nav_texts

    def click_nav(label, shot, name):
        try:
            loc = page.locator(f'nav button:has-text("{label}"), nav a:has-text("{label}"), [role="navigation"] button:has-text("{label}")').first
            if loc.count()==0:
                loc = page.get_by_role('button', name=label).first
            loc.click(timeout=5000)
            page.wait_for_timeout(1800)
            results['steps'].append({'name':name,'shot':snap(page,shot),'info':info(page,name)})
            return True
        except Exception as e:
            results['steps'].append({'name':name,'error':str(e)})
            return False

    for label, shot, name in [
        ('Proyectos','03-proyectos','proyectos'),
        ('Mi intervención','04-mi-intervencion','mi-intervencion'),
        ('Agentes','05-agentes','agentes'),
        ('Conocimiento','06-conocimiento','conocimiento'),
        ('Trazabilidad','07-trazabilidad','trazabilidad'),
        ('Gobierno','08-gobierno','gobierno'),
    ]:
        click_nav(label, shot, name)

    # go to projects and open ARQUX
    click_nav('Proyectos','09-proyectos-again','proyectos-again')
    try:
        page.locator('text=ARQUX').first.click(timeout=5000)
        page.wait_for_timeout(1800)
        results['steps'].append({'name':'project-arqux','shot':snap(page,'10-project-arqux'),'info':info(page,'project-arqux')})
    except Exception as e:
        results['steps'].append({'name':'project-arqux','error':str(e)})

    # try open a cycle if visible
    try:
        page.locator('text=CYCLE-19').first.click(timeout=4000)
        page.wait_for_timeout(1800)
        results['steps'].append({'name':'cycle-19','shot':snap(page,'11-cycle-19'),'info':info(page,'cycle-19')})
    except Exception as e:
        results['steps'].append({'name':'cycle-19','error':str(e)})

    # responsive
    for w,h,name in [(1280,800,'12-responsive-1280'),(390,844,'13-responsive-390'),(1440,900,'14-responsive-1440')]:
        page.set_viewport_size({'width':w,'height':h})
        page.wait_for_timeout(900)
        results['steps'].append({'name':name,'shot':snap(page,name, full=False)})

    # zoom 200% simulation
    page.set_viewport_size({'width':1440,'height':900})
    page.evaluate('document.body.style.zoom="2"')
    page.wait_for_timeout(900)
    results['steps'].append({'name':'zoom-200','shot':snap(page,'15-zoom-200', full=False)})
    page.evaluate('document.body.style.zoom="1"')

    # keyboard test
    page.goto(BASE, wait_until='domcontentloaded', timeout=60000)
    page.wait_for_timeout(2500)
    page.keyboard.press('Tab'); page.wait_for_timeout(300)
    page.keyboard.press('Tab'); page.wait_for_timeout(300)
    page.keyboard.press('Tab'); page.wait_for_timeout(300)
    focus = page.evaluate('''() => { const e=document.activeElement; return e?{tag:e.tagName,text:(e.innerText||'').trim().slice(0,80),aria:e.getAttribute('aria-label'),role:e.getAttribute('role'),outline:getComputedStyle(e).outlineStyle,boxShadow:getComputedStyle(e).boxShadow}:null }''')
    results['keyboard_focus'] = focus
    results['steps'].append({'name':'keyboard-focus','shot':snap(page,'16-keyboard-focus', full=False)})

    # search
    try:
        page.keyboard.press('Control+k')
        page.wait_for_timeout(800)
        results['steps'].append({'name':'search-open','shot':snap(page,'17-search-open', full=False)})
        page.keyboard.press('Escape')
    except Exception as e:
        results['steps'].append({'name':'search-open','error':str(e)})

    # reduced motion? check
    rm = page.evaluate('() => matchMedia("(prefers-reduced-motion: reduce)").matches')
    results['prefers_reduced_motion'] = rm

    # axe-like quick checks
    a11y = page.evaluate('''() => {
      const q=s=>Array.from(document.querySelectorAll(s));
      const visible=e=>{const r=e.getBoundingClientRect();const st=getComputedStyle(e);return r.width>0&&r.height>0&&st.visibility!=='hidden'&&st.display!=='none'};
      return {
        html_lang: document.documentElement.lang,
        title: document.title,
        main_count: q('main,[role="main"]').length,
        nav_count: q('nav,[role="navigation"]').length,
        h1_count: q('h1').length,
        skip_links: q('a[href^="#"],a.skip,a[href*="main"]').map(a=>({text:a.innerText.trim(),href:a.getAttribute('href'),visible:visible(a)})).slice(0,10),
        buttons_no_name: q('button').filter(b=>visible(b) && !b.innerText.trim() && !b.getAttribute('aria-label') && !b.getAttribute('aria-labelledby') && !b.getAttribute('title')).length,
        links_no_name: q('a').filter(a=>visible(a) && !a.innerText.trim() && !a.getAttribute('aria-label') && !a.getAttribute('aria-labelledby') && !a.getAttribute('title')).length,
        tabindex_positive: q('[tabindex]').filter(e=>Number(e.getAttribute('tabindex'))>0).length,
      };
    }''')
    results['a11y_quick'] = a11y

    context.close(); browser.close()

(OUT/'tecnica/browser-audit.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
print('ok', len(results['steps']))
