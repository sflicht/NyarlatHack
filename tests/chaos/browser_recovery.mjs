import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {createContext,runInContext} from 'node:vm';
import {gzipSync} from 'node:zlib';

const read=file=>readFileSync(new URL('../../chaos/standalone/'+file,import.meta.url),'utf8');
const run=read('run.js'),worker=read('worker.js');

// The same record format and worker messages, with a fresh script context on
// each reload. No browser, game binary or third-party database needed.
function database(records) {
  const store={
    get:key=>({result:structuredClone(records.get(key))}),
    getAll:range=>({result:structuredClone([...records].filter(([k])=>range(k)).map(([,v])=>v))}),
    put:(value,key)=>records.set(key,structuredClone(value)),
    add(value,key) {
      const id=key.join('/');
      assert(!records.has(id),'a completed input must never be overwritten');
      this.put(value,id);
    },
    delete(key) {
      if (typeof key==='string') records.delete(key);
      else for (const k of records.keys()) if (key(k)) records.delete(k);
    }
  };
  return {
    close(){},
    transaction(){
      const tx={objectStore:()=>store};
      queueMicrotask(()=>tx.oncomplete());
      return tx;
    }
  };
}

async function engine({name,pet,saved,log,onFrame,onFinish}) {
  const device={read(stream,bytes,start,n){
    assert(!log.replaying,'recovery attempted a fresh random draw');
    bytes.fill(-41,start,start+n);
    return n;
  }};
  log.observeRandom({getDevice:()=>({stream_ops:device}),lookupPath:()=>({node:{}})});
  let turn=saved?.turn||0;
  for (;;) {
    const bytes=new Int8Array(4);
    device.read(null,bytes,1,2);
    const time=log.clock(()=>{assert(!log.replaying);return Date.now();});
    const lines=Array(24).fill('');
    lines[0]=[pet,time,...bytes].join(' ');
    if (turn) {
      lines[22]=name+' St:14';
      lines[23]='Dlvl:1 HP:12(12)'+(name==='Finch'?'':' T:'+turn);
    }
    const offer=name==='Dreamer' && turn===2;
    const key=await onFrame({lines,input:offer?6:turn?1:8,turn,
      market:offer?{name:'cobbler'}:undefined});
    if (key==='S' || key==='q') return onFinish({},key==='S'?{turn}:null,{readdir:()=>[]});
    turn++;
  }
}

async function open(records,lock=true) {
  let receive;
  const wait=()=>new Promise(resolve=>{receive=resolve;});
  const progress=[],downloads=[];
  const ctx=createContext({
    Uint8Array,Response,TransformStream,DecompressionStream,crypto,engine,
    self:{close(){}},console:{error(){}},navigator:{locks:{request:(name,opts,fn)=>fn(lock)}},
    importScripts:()=>runInContext(run+'\nstartGame=engine;',ctx),
    fetch:path=>{downloads.push(path);return new Response(gzipSync(''));},
    indexedDB:{open(){
      const request={result:database(records)};
      queueMicrotask(()=>request.onsuccess());
      return request;
    }},
    IDBKeyRange:{upperBound:()=>k=>!k.includes('/'),bound:([slot],[,last])=>k=>k.startsWith(slot+'/') && Number(k.split('/')[1])<=last},
    postMessage:data=>data.message ? progress.push(data.message) : receive(structuredClone(data))
  });
  const reply=wait();
  runInContext(worker,ctx);
  const {slots}=await reply;
  const send=data=>{
    const reply=wait();
    ctx.self.onmessage({data});
    return reply;
  };
  assert.deepEqual(downloads,[],'idle tabs should not load a dungeon');
  return {slots,progress,downloads,send,choose:character=>send(structuredClone({character}))};
}

test('reload verifies every prompt, restores only the latest one and can continue again',async()=>{
  const records=new Map([['game',{turn:3}]]);
  const initial=await open(records);
  await initial.choose({name:'Rook',pet:'cat'});
  assert.equal(records.size,1,'uncommitted character creation');
  let last;
  for (let i=0;i<66;i++) last=await initial.send('.');
  const resumed=await open(records);
  const [{key},legacy]=resumed.slots;
  assert.equal(legacy.key,'game');
  assert.equal(resumed.slots[0].interrupted,true);
  const count=records.size;
  assert.deepEqual(await resumed.choose({resume:key}),last);
  assert(resumed.progress.some(message=>message.includes('64 of 67')));
  assert.equal(records.size,count);
  assert.equal((await resumed.send('.')).frame.turn,67);
  assert((await resumed.send('S')).frame.saved);
  assert.equal(records.size,2);
  const saved=await open(records);
  assert.equal((await saved.choose({resume:key})).frame.turn,67);
  last=await saved.send('.');
  const again=await open(records);
  assert.equal(again.slots.length,2,'one button per character');
  assert.deepEqual(await again.choose({resume:key}),last);
  assert.equal((await again.send('q')).frame.saved,false);
  assert.deepEqual([...records.keys()],['game']);
});

test('a second tab cannot advance a slot and a damaged replay leaves the last save intact',async()=>{
  const records=new Map([['game',{turn:25}]]);
  const first=await open(records);
  assert.equal((await first.choose({resume:'game'})).frame.turn,25);
  await first.send('.');
  const busy=await open(records,false);
  assert.match((await busy.choose({resume:'game'})).failure,/another tab/);
  assert.deepEqual(busy.downloads,[]);
  records.get('game/0').random[0][0]++;
  const interrupted=await open(records);
  assert.match((await interrupted.choose({resume:'game'})).failure,/last manual save/);
  assert.deepEqual(records.get('game'),{turn:25});
  const fallback=await open(records);
  assert.equal(fallback.slots[0].interrupted,false);
  assert.equal((await fallback.choose({resume:'game'})).frame.turn,25);
});

test('an incomplete interrupted game without a manual save stays available for retry',async()=>{
  const records=new Map();
  const first=await open(records);
  await first.choose({name:'Finch',pet:'dog'});
  await first.send('n');
  const last=await first.send('.');
  const {key}=(await open(records)).slots[0];
  const id=key+'/2',row=records.get(id);
  records.delete(id);
  const before=structuredClone(records);
  const retry=await open(records);
  assert.match((await retry.choose({resume:key})).failure,/recovery data is still/);
  assert.deepEqual(records,before);
  records.set(id,row);
  const repaired=await open(records);
  assert.deepEqual(await repaired.choose({resume:key}),last);
});

test('a finished run can branch at the last market, with no slot or second score',async()=>{
  const records=new Map([['old',{turn:25}]]);
  const first=await open(records);
  await first.choose({name:'Dreamer',pet:'cat'});
  await first.send('n');
  const market=await first.send('.');
  await first.send('y');
  const end=await first.send('q');
  const {dream}=end.frame;
  assert.equal(dream.label,'The cobbler');
  assert.equal(dream.turn,2);
  assert.deepEqual([...records.keys()],['old']);
  for (const mode of ['wake','save','play']) {
    const copy=await open(records);
    const start=await copy.choose({dream});
    assert.deepEqual(start.frame.lines,market.frame.lines);
    assert.equal(start.frame.input,6);
    assert.equal(start.frame.remaining,64);
    let next=await copy.send('n');
    assert.equal(next.frame.remaining,63);
    if (mode==='play') {
      for (let i=0;i<63;i++) next=await copy.send('.');
    } else next=await copy.send(mode==='wake'?{wake:true}:'S');
    assert.deepEqual(next.frame,{ended:true});
    assert.deepEqual([...records],[['old',{turn:25}]]);
  }
});

test('a missing dream input cannot leave a dead character available to continue',async()=>{
  const records=new Map();
  const first=await open(records);
  await first.choose({name:'Dreamer',pet:'cat'});
  await first.send('n');
  await first.send('.');
  const [{key}]=(await open(records)).slots;
  assert(records.delete(key+'/1'));
  const {frame}=await first.send('q');
  assert.equal(frame.ended,true);
  assert.equal(frame.dream,undefined);
  assert.equal(records.size,0);
});
