import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {bindMap,destination} from '../../chaos/web/map.js';
import {catalogue,shortcut,loadActions,assign,suggestions,perform,COMMAND,TARGET,
        DIRECTION,MORE,PICK,QUESTION} from '../../chaos/web/controls.js';

const book=catalogue(JSON.parse(readFileSync(new URL('../../chaos/web/commands.json',import.meta.url))));
const cmd=name=>book.commands.find(row=>row.name===name);

test('every command can occupy a slot, swap and survive a reload without changing keys',()=>{
  const prefs=loadActions(book);
  for (const row of book.commands) {
    assign(prefs.quick,0,row);
    assign(prefs.quick,4,row);
    assert.equal(new Set(prefs.quick).size,6);
    const restored=loadActions(book,{quick:prefs.quick.map(shortcut)});
    assert.equal(restored.quick[4],row);
    assert.deepEqual(restored.quick,prefs.quick);
  }
  assert.deepEqual(loadActions(book,{quick:Array(6).fill('x')}),loadActions(book));
});

test('suggestions adapt to visible cues and recent actions without moving shortcuts',()=>{
  const prefs=loadActions(book);
  const f={cursor:[10,5],lines:Array(24).fill(''),tiles:[[9,5,-1,'+']]};
  const ids={door:1062,t2049:1062,t2050:1063};
  const pick=()=>suggestions(book,prefs,f,ids).map(row=>row.name);
  const original=[...prefs.quick];
  prefs.recent=['cast','zap','zap','quit','save'].map(cmd);
  assert.deepEqual(pick(),['zap','cast','kick']); // a book also looks like +
  for (const door of [2049,2050]) {
    f.tiles[0][2]=door;
    assert.deepEqual(pick(),['kick','untrap','zap']);
  }
  f.lines[0]='You feel more confident in your spell casting skills.';
  assert.equal(pick()[0],'enhance');
  f.lines[0]='There is a staircase down here.';
  assert.equal(pick()[0],'down');
  assert.deepEqual(prefs.quick,original);
  assign(prefs.quick,5,cmd('kick'));
  f.lines[23]='Hungry';
  assert.deepEqual(pick(),['down','eat','untrap']);
  assert.equal(loadActions(book,{recent:Array(70).fill('z')}).recent.length,24);
});

test('travel sends one destination only after a native target request',async()=>{
  assert.equal(destination(0,1),257);
  assert.equal(destination(78,21),1935);
  for (const p of [[-1,1],[79,1],[1,0],[1,22],[1.5,4]]) assert.equal(destination(...p),undefined);
  for (const input of [COMMAND,MORE,DIRECTION,PICK,QUESTION,TARGET]) {
    for (const reply of [{input:TARGET},{input:MORE},{input:TARGET,ended:true},{input:QUESTION}]) {
      const keys=[];
      await perform({input},{destination:257},async key=>{keys.push(key);return reply;});
      assert.deepEqual(keys,input!==COMMAND?[]:reply.input===TARGET&&!reply.ended?['_',257]:['_']);
    }
  }
  await perform({input:COMMAND,arg:2},{destination:257},()=>assert.fail());
});

test('tap, hold, drag, pinch and cancellation are mutually exclusive',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});
  const map={getBoundingClientRect:()=>({left:10,top:20}),setPointerCapture(){}};
  let view={anchor:[0,0],unit:32},mark;
  const sent=[];
  const cancel=bindMap(map,{view:()=>view,move:v=>view=v,mark:p=>mark=p,
    canTravel:x=>x>0,select:(...args)=>sent.push(args)});
  const fire=(name,x=48,id=1)=>map['onpointer'+name]({button:0,pointerId:id,clientX:x+10,clientY:68});
  const hold=()=>t.mock.timers.tick(500);
  fire('down');fire('up');hold();
  fire('down');hold();assert.deepEqual(mark,[1,1]);fire('up');assert.equal(mark,null);
  fire('down',12);hold();fire('up',12);
  fire('down',63);fire('move',65);hold();fire('up',65);
  fire('down');hold();fire('cancel');fire('up');
  fire('down');cancel();hold();fire('up');
  fire('down');hold();fire('move',80);fire('up',80);
  assert.deepEqual(view,{unit:32,anchor:[32,0]});
  fire('down');fire('down',112,2);fire('move',176,2);
  assert.deepEqual(view,{unit:64,anchor:[16,-48]});
  fire('up',176,2);hold();fire('up');
  assert.deepEqual(sent,[[1,1,false],[1,1,true]]);
});
