import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,existsSync,readdirSync} from 'node:fs'
import {join} from 'node:path'

/* BLP-009: i18n extensible — un archivo por idioma en src/v5/i18n/,
 * registry con fallback lang→en→es, manifest servido por serve_ui,
 * selector dinámico y formatos BCP-47. */

const STATIC=new URL('../src/arqux/ui/static/',import.meta.url).pathname
const V5=join(STATIC,'src/v5')
const rd=f=>readFileSync(join(V5,f),'utf8')

test('locale.mjs es núcleo puro: registry + fallback + API pública intacta',()=>{
  const l=rd('locale.mjs')
  for(const fn of ['registerLocale','locales','loadLocale','plural','uiText','tr','setLocale','locale','translateShell'])
    assert.ok(new RegExp(`export (async )?(function|const) ${fn}`).test(l),'falta '+fn)
  assert.ok(!/"Ampliar diagrama"/.test(l),'el dict sigue embebido en el núcleo')
  assert.ok(/fallback|en|es/.test(l)&&/return 'es'/.test(l),'sin cadena de fallback')
})

test('convención de pack: meta + dict + shell exportados por archivo en i18n/',async()=>{
  const dir=join(V5,'i18n')
  const files=readdirSync(dir).filter(f=>f.endsWith('.mjs'))
  assert.ok(files.length>=2,'se esperan al menos en.mjs y un pack de verificación')
  for(const f of files){
    const mod=await import(join(dir,f))
    const p=mod.default||mod
    assert.ok(p.meta?.code&&p.meta?.bcp47&&p.meta?.name,f+': meta incompleta')
    assert.equal(p.meta.code,f.replace('.mjs',''),f+': meta.code ≠ nombre de archivo')
    assert.ok(p.dict&&typeof p.dict==='object',f+': sin dict')
  }
})

test('serve_ui expone GET /i18n/manifest.json de solo lectura',()=>{
  const s=readFileSync(new URL('../src/arqux/serve_ui.py',import.meta.url).pathname,'utf8')
  assert.ok(s.includes('/i18n/manifest.json'),'ruta ausente')
  assert.ok(/i18n_dir\.glob\(\"\*\.mjs\"\)/.test(s),'no lista por convención')
  assert.ok(!/do_POST[\s\S]{0,2000}i18n\/manifest/.test(s),'el manifest no debe aceptar POST')
})

test('selector #language es dinámico y navigator usa prefijo BCP-47',()=>{
  const app=rd('app.mjs')
  assert.ok(/initI18n/.test(app)&&/i18n\/manifest\.json/.test(app),'sin initI18n desde manifest')
  assert.ok(/rebuildLanguageOptions/.test(app),'selector no generado')
  assert.ok(/navigator\.language[^;]*split\('-'\)/.test(app),'navigator.language sigue binario')
  assert.ok(/document\.documentElement\.lang=locale\(\)/.test(app),'html lang no dinámico')
  assert.ok(/loadLocale\(e\.target\.value\)/.test(app),'onchange no carga el pack bajo demanda')
})

test('persistencia: la elección del usuario no se sanitiza de vuelta a es/en',()=>{
  const st=rd('state.mjs')
  assert.ok(/validLocale/.test(st)&&!/\['es','en'\]/.test(st),'state.mjs whitelist dura es/en')
  const pp=readFileSync(new URL('../src/arqux/portal_preferences.py',import.meta.url).pathname,'utf8')
  assert.ok(!/"locale":\s*\(/.test(pp),'portal_preferences enum-era locale')
  assert.ok(/"locale",\s*"groups"/.test(pp)&&/_LOCALE\.fullmatch/.test(pp),'locale fuera del set permitido o sin validación')
  const app=rd('app.mjs')
  assert.ok(/restoreLocalePref/.test(app)&&/await loadLocale\(saved\)/.test(app),'sin restauración del locale guardado')
})

test('packs presentes en el árbol estático',()=>{
  assert.ok(existsSync(join(V5,'i18n/en.mjs')),'falta en.mjs')
  assert.ok(existsSync(join(V5,'i18n/zz.mjs')),'falta el pack de verificación zz.mjs')
})
