import test from 'node:test'
import assert from 'node:assert/strict'
import {group,modify,workbench,projectState,restore,merge} from '../src/arqux/ui/static/src/v5/state.mjs'

const base=()=>({order:['a','b','c','d'],hidden:[],wide:[],collapsed:[]})

test('group keeps offered ids, deduplicates and filters flags by order',()=>{
  const g=group({order:['b','b'],hidden:['a','x'],wide:['b'],collapsed:['b']},['a','b','c'])
  assert.deepEqual(g,{order:['b','a','c'],hidden:['a'],wide:['b'],collapsed:['b']})
})

test('modify inserts before and after with exact index semantics',()=>{
  const g=group(base())
  assert.deepEqual(modify(g,'a','move','c','before').order,['b','a','c','d'])
  assert.deepEqual(modify(g,'a','move','c','after').order,['b','c','a','d'])
  assert.deepEqual(modify(g,'d','move','a','before').order,['d','a','b','c'])
  assert.deepEqual(modify(g,'d','move','a','after').order,['a','d','b','c'])
  assert.deepEqual(modify(g,'a','move','d','after').order,['b','c','d','a'])
})

test('modify treats self-drop and unknown target as no-op',()=>{
  const g=group(base())
  assert.deepEqual(modify(g,'a','move','a','before').order,['a','b','c','d'])
  assert.deepEqual(modify(g,'a','move','a','after').order,['a','b','c','d'])
  assert.deepEqual(modify(g,'a','move','missing','before').order,['a','b','c','d'])
})

test('modify preserves up/down/move and toggles flags',()=>{
  const g=group(base())
  assert.deepEqual(modify(g,'b','up').order,['b','a','c','d'])
  assert.deepEqual(modify(g,'b','down').order,['a','c','b','d'])
  assert.deepEqual(modify(g,'a','move','c').order,['b','c','a','d'])
  const h=modify(g,'a','hidden')
  assert.deepEqual(h.hidden,['a'])
  assert.deepEqual(modify(h,'a','hidden').hidden,[])
  const w=modify(g,'a','wide')
  assert.deepEqual(w.wide,['a'])
  const c=modify(g,'a','collapsed')
  assert.deepEqual(c.collapsed,['a'])
})

test('modify rejects an id absent from the group',()=>{
  assert.throws(()=>modify(group(base()),'z','move','a','before'),RangeError)
})

test('workbench and projectState round-trip one group per layout',()=>{
  const workbenchPref=workbench({version:1,locale:'es',density:'compact',motion:'system',interval:0,groups:{
    'home-overview.sections':{order:['b','a'],hidden:['b'],wide:['a'],collapsed:[]},
    'project-overview.metrics':{order:['m2','m1'],hidden:[],wide:['m2'],collapsed:[]},
  }},'es')
  const doc=projectState({
    schema_version:1,
    tabs:[{id:1,stack:[{id:'home',view:'overview'}],pos:0}],
    active:1,next:2,
    prefs:{workbench:workbenchPref},
  },'es')
  assert.equal(doc.schema_version,1)
  assert.deepEqual(Object.keys(doc.prefs.workbench.groups).sort(),['home-overview.sections','project-overview.metrics'])
  assert.deepEqual(doc.prefs.workbench.groups['home-overview.sections'],{order:['b','a'],hidden:['b'],wide:['a'],collapsed:[]})
  const restored=restore(JSON.parse(JSON.stringify(doc)),'es')
  assert.deepEqual(restored.prefs.workbench.groups['project-overview.metrics'],{order:['m2','m1'],hidden:[],wide:['m2'],collapsed:[]})
  assert.deepEqual(restored.tabs[0].stack[0].id,'home')
})

test('workbench ignores invalid group keys and keeps version 1',()=>{
  const w=workbench({version:1,groups:{'Bad Key':{order:['a']},'ok.layout.sections':{order:['a'],hidden:['a']}}},'es')
  assert.equal(w.version,1)
  assert.deepEqual(Object.keys(w.groups),['ok.layout.sections'])
  assert.deepEqual(w.groups['ok.layout.sections'].hidden,['a'])
})

const layoutDoc=groups=>({schema_version:1,tabs:[{id:1,stack:[{id:'home',view:'overview'}],pos:0}],active:1,next:2,prefs:{workbench:workbench({version:1,groups},'es')}})
const clone=x=>JSON.parse(JSON.stringify(x))

test('merge combines independent layout groups and flags same-group conflicts',()=>{
  const base=layoutDoc({
    'home-overview.sections':{order:['a','b','c'],hidden:[],wide:[],collapsed:[]},
    'project-overview.sections':{order:['p1','p2'],hidden:[],wide:[],collapsed:[]},
  })
  const local=clone(base);local.prefs.workbench.groups['home-overview.sections'].order=['b','a','c']
  const remote=clone(base);remote.prefs.workbench.groups['project-overview.sections'].order=['p2','p1']
  const merged=merge(base,local,remote)
  assert.deepEqual(merged.conflicts,[])
  assert.deepEqual(merged.value.prefs.workbench.groups['home-overview.sections'].order,['b','a','c'])
  assert.deepEqual(merged.value.prefs.workbench.groups['project-overview.sections'].order,['p2','p1'])

  const localConflict=clone(base);localConflict.prefs.workbench.groups['home-overview.sections'].order=['b','a','c']
  const remoteConflict=clone(base);remoteConflict.prefs.workbench.groups['home-overview.sections'].order=['a','c','b']
  const conflicted=merge(base,localConflict,remoteConflict)
  assert.ok(conflicted.conflicts.includes('prefs.workbench.groups.home-overview.sections'))
  assert.deepEqual(conflicted.value.prefs.workbench.groups['home-overview.sections'].order,['b','a','c'])
})
