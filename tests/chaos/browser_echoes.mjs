// The same source used by the standalone worker, with only its filesystem mocked.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import test from 'node:test';

const read = path => readFileSync(new URL('../../chaos/'+path,import.meta.url),'utf8');
test('inventory art follows the selector without occupying a cell or surviving a repaint',()=>{
  const Screen=runInNewContext(read('standalone/screen.js')+'\nScreen',{TextDecoder});
  const s=new Screen();
  const feed=text=>s.feed(new TextEncoder().encode(text));
  feed('\x1b[6;74');
  feed('567za - a bag\r\n\x1b[0;74568z!\x1b[1z');
  const frame=s.frame();
  assert.equal(frame.items.a,74567);
  assert.equal(frame.lines[0],'a - a bag');
  assert.equal(frame.tiles.length,1);
  assert.equal(frame.tiles[0][2],74568);
  feed('\x1b[H\x1b[K');
  assert.equal(s.frame().items,undefined);
});

const pack = {footsteps:read('packs/footsteps.lua'),retrace:read('packs/retrace.lua')};
for (const name of ['bell','step','blood','flight']) pack[name]=read('packs/echoes/'+name+'.lua');
const Director=runInNewContext(read('standalone/director.js')+'\nDirector',{ECHO_PACK:pack});
function session(legacy=false) {
  const files=new Map();
  const fs={
    analyzePath:name=>({exists:files.has(name)}),readFile:name=>files.get(name),
    writeFile:(name,text)=>files.set(name,text)
  };
  const game=new Director(fs,false,legacy);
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

function entering(legacy=false) {
  const s=session(legacy);
  const point={safe:2,budget:3,last_id:1,sanity:100,turn:120};
  s.emit('safe_point','level_enter',{safe:1});
  s.emit('safe_point','level_enter',point);
  return {...s,point};
}

test('the same stairs lead to different stalls based on public evidence',()=>{
  for(const [reason,count,stall] of [['backtrack',1,6],['kill',3,5],['pray',1,3],['eat',1,0]]) {
    const {game,emit,point}=entering();
    for(let i=0;i<count;i++)
      emit(reason,reason==='pray'?'confirmed':'',{...point,phase:reason==='backtrack'?'result':'attempt'});
    assert.equal(game.choice()?.value??0,stall);
  }
  const {game,emit,point}=entering();
  assert.equal(game.choice(),undefined);
  emit('pray','cancelled',point);
  emit('kill','',{...point,phase:'attempt'});
  assert.equal(game.choice(),undefined);
  emit('sanity','',{...point,vitals:{hp:4,hp_max:10,power:1,power_max:10}});
  assert.equal(game.choice().value,3);
  emit('sanity','',{...point,vitals:{hp:9,hp_max:10,power:1,power_max:10}});
  assert.equal(game.choice().value,4);
});

test('a door habit needs witnessed completed attempts on distinct turns',()=>{
  const {game,emit,point}=entering();
  const door=(turn,notice,finish)=>{
    const root=game.seq+1;
    for(const stage of ['started',...(notice?['notice']:[]),...(finish?['completed']:[])])
      emit('observation','',{...point,turn,observation:{stage,root_seq:root,operation:'door_open',fact:'opened'}});
  };
  door(120,true,true);door(120,true,true);door(121,false,true);door(122,true,false);
  assert.equal(game.choice(),undefined);
  door(123,true,true);
  assert.equal(game.choice().value,1);
  emit('sanity','',{...point,turn:124,budget:1});
  assert.equal(game.choice().mutation,'door_reluctance');
});

test('two real sales unlock a buyback, duplicate receipts and refusals do not',()=>{
  const {game,emit,point}=entering();
  const sell=(id,value,turn,answer)=>{
    const props={...point,turn,last_id:id,sanity:92};
    emit('ack','ok',{...props,status:'accepted',mutation:'night_market',value,id});
    emit('apply','market:'+answer,props);
    emit('apply','market:'+answer,props);
    assert.equal(game.choice(),undefined);
    emit('safe_point','level_enter',{...props,turn:turn+200});
    assert.equal(game.choice(),undefined);
    emit('safe_point','level_enter',{...props,turn:turn+201});
  };
  sell(2,2,200,'accepted');
  sell(3,1,410,'declined');
  assert.equal(game.choice(),undefined);
  sell(4,3,630,'accepted');
  assert.equal(game.choice().value,7);
  sell(5,7,860,'collected');
  assert.equal(game.choice(),undefined);
});

test('the child returns 4 Sanity, so it waits until a refund cannot pass 100',()=>{
  for (const [sanity,child] of [[96,true],[97,false]]) {
    const {game,emit,point}=entering();
    const sell=(id,value,turn)=>{
      const props={...point,turn,last_id:id,sanity};
      emit('ack','ok',{...props,status:'accepted',mutation:'night_market',value,id});
      emit('apply','market:accepted',props);
      emit('safe_point','level_enter',{...props,turn:turn+200});
      emit('safe_point','level_enter',{...props,turn:turn+201});
    };
    sell(2,2,200);
    sell(3,3,410);
    assert.equal(game.choice()?.value===7,child);
  }
});

test('distinct actions outrank walking and fighting, old input logs keep their order',()=>{
  for(const legacy of [false,true]) {
    const {game,emit,point}=entering(legacy);
    emit('backtrack','',point);
    for(let i=0;i<3;i++)emit('kill','',{...point,phase:'attempt'});
    emit('read','',{...point,phase:'attempt'});
    emit('backtrack','',point);
    assert.equal(game.choice().value,legacy?6:4);
    emit('pray','confirmed',{...point,phase:'attempt'});
    for(let i=0;i<3;i++)emit('kill','',{...point,phase:'attempt'});
    assert.equal(game.choice().value,legacy?5:3);
    emit('haunting','accepted',point);
    emit('haunting','bound_trail',point);
    emit('backtrack','',point);
    assert.equal(game.choice().value,legacy?6:2);
    emit('sanity','',{...point,vitals:{hp:2,hp_max:12,power:6,power_max:6}});
    assert.equal(game.choice().value,3);
  }
});
