// The same source used by the standalone worker, with only its filesystem mocked.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import test from 'node:test';

const read = path => readFileSync(new URL('../../chaos/'+path,import.meta.url),'utf8');
const pack = {footsteps:read('packs/footsteps.lua'),retrace:read('packs/retrace.lua')};
for (const name of ['bell','step','blood','flight']) pack[name]=read('packs/echoes/'+name+'.lua');
const Director=runInNewContext(read('standalone/director.js')+'\nDirector',{ECHO_PACK:pack});
function session() {
  const files=new Map();
  const fs={
    analyzePath:name=>({exists:files.has(name)}),readFile:name=>files.get(name),
    writeFile:(name,text)=>files.set(name,text)
  };
  const game=new Director(fs,false);
  function emit(event,detail='',props={}) {
    const seq=game.seq+1;
    game.ingest({event,phase:'result',seq,detail,turn:seq+2,sanity:91,...props});
    game.remember();
  }
  function observe(stage) {
    emit('observation','',{observation:{
      stage,operation:'whistling',root_seq:1,fact:'sound_normal'
    }});
  }
  return {files,fs,game,emit,observe,curio:()=>files.get('/run/curio.lua')};
}

test('each actual ending chooses one immutable source, including across restore', () => {
  for (const [result,expected] of Object.entries({
    bound_cost:'step',bound_ward:'step',bound_trail:'step',befriended:'step',expired:'flight',killed:'blood'
  })) {
    const {fs,game,emit,curio}=session();
    emit('haunting','accepted');
    emit('kill','',{phase:'attempt'});
    emit('haunt_step');
    assert.equal(curio(),undefined);
    emit('haunting',result);
    assert.equal(curio(),pack[expected]);
    const restored=new Director(fs,true);
    restored.anchor({seq:5,turn:13,sanity:88},'P');
    restored.memory=pack.bell;
    restored.remember();
    assert.equal(curio(),pack[expected]);
    assert.equal(game.journal.filter(([,text])=>text.includes('joined')).length,Number(result.startsWith('bound')));
  }
});

test('no story from a rejection, a stray ending, an incomplete whistle or an attempted kill', () => {
  const {files,fs,emit,observe,curio}=session();
  observe('started');
  observe('notice');
  emit('session','restore');
  emit('haunting','rejected');
  emit('haunting','killed');
  emit('kill','',{phase:'attempt'});
  emit('safe_point','level_enter');
  emit('safe_point','level_enter');
  assert.equal(curio(),undefined);
  files.set('/run/haunting.lua',pack.footsteps);
  assert.doesNotThrow(()=>new Director(fs,true));
  files.set('/run/haunting.lua','unknown');
  assert.throws(()=>new Director(fs,true));
});

test('only a completed whistle offers Afterbell, and a live hunt takes priority', () => {
  for (const hunt of [false,true]) {
    const {emit,observe,curio}=session();
    observe('started'); observe('notice'); observe('completed');
    if (hunt) emit('haunting','accepted');
    emit('safe_point','level_enter'); emit('safe_point','level_enter');
    if (!hunt) {assert.equal(curio(),pack.bell);continue;}
    assert.equal(curio(),undefined);
    emit('haunting','bound_ward');
    assert.match(curio(),/Hound's Heel/);
    assert.match(curio(),/Your whistle on turn 5. Return toward Sanity 91/);
  }
});

test('a separate earlier action can shape every last note with bounded public numbers', () => {
  for (const outcome of ['bound_cost','killed','expired']) {
    const {emit,curio}=session();
    emit('pray','confirmed',{turn:7,sanity:85});
    emit('haunting','accepted');
    emit('haunting',outcome);
    assert.match(curio(),/Your prayer on turn 7. Return toward Sanity 85/);
    assert.ok(Buffer.byteLength(curio())<=4096);
  }
  const {emit,curio}=session();
  emit('pray','confirmed',{sanity:'invalid'});
  emit('haunting','accepted');
  emit('haunting','expired');
  assert.equal(curio(),pack.flight);
});

test('the record distinguishes a hunt that ended from a hound that died later',()=>{
  const {game,emit}=session();
  emit('haunting','accepted');
  emit('haunting','expired');
  emit('haunting','killed');
  assert.match(game.journal.at(-1)[1], /no longer bargain/);
});
