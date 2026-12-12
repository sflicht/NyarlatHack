'use strict';
// Native stack switching avoids expanding every possible calling function.
// Select the runtime before loading either module. Both use the same save format.
const stackSwitch=typeof WebAssembly.Suspending==='function' && typeof WebAssembly.promising==='function';
importScripts(stackSwitch?'fast.js':'engine.js','screen.js','director.js','run.js');

let resolveInput, configure, exited = false;
const tell = message => postMessage({message});
function fail(error) {
  console.error(error);
  postMessage({failure:'Could not run the game. Reload to retry. Your last successful save stays in this browser.'});
}
self.onunhandledrejection = e => {
  if (exited && e.reason?.name === 'ExitStatus' && e.reason.status === 0) e.preventDefault();
  else fail(e.reason);
};
self.onmessage = ({data}) => {
  if (configure && data?.character) {
    configure(data.character);
    configure=null;
    return;
  }
  const position = Number.isInteger(data) && data > 256 && data < 256 + 21*80 && (data-256)%80 !== 0;
  if (!resolveInput || (!position && (typeof data !== 'string' || data.length !== 1))) return;
  const accept = resolveInput;
  resolveInput = null;
  accept(data);
};
let position='',title='';
function onFrame(frame) {
  if (frame.input===1) {
    position=(frame.lines[23].match(/^\S+/)?.[0]||'')+' · Turn '+(frame.lines[23].match(/T:(\d+)/)?.[1]||'?');
    title=frame.lines[22].split(/\s+St:/)[0].trim();
  }
  postMessage({frame});
  return new Promise(resolve=>{resolveInput=resolve;});
}

// Store one complete engine save together with the history it belongs to.
async function openStore() {
  return new Promise((resolve,reject)=>{
    const request=indexedDB.open('NyarlatHack',1);
    request.onupgradeneeded=()=>request.result.createObjectStore('saves');
    request.onsuccess=()=>resolve(request.result);
    request.onerror=()=>reject(request.error);
  });
}
function checkpoint(db, key, files) {
  return new Promise((resolve,reject)=>{
    const tx=db.transaction('saves',files===undefined ? 'readonly' : 'readwrite');
    const store=tx.objectStore('saves');
    const op=key===undefined ? store.getAll() : files===undefined ? store.get(key)
      : files ? store.put(files,key) : store.delete(key);
    tx.oncomplete=()=>resolve(op.result);
    tx.onabort=()=>reject(tx.error);
  });
}

let received=0;
async function load(path) {
  const res=await fetch(path);
  if (!res.ok) throw Error(path+' unavailable');
  const progress=new TransformStream({
    transform(chunk,controller) {
      const prev=received;
      received+=chunk.length;
      if ((received>>17)!==(prev>>17)) tell('Loading dungeon · '+(received/1048576).toFixed(1)+' MB');
      controller.enqueue(chunk);
    }
  });
  const raw=res.body.pipeThrough(progress).pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(raw).arrayBuffer());
}
async function boot() {
  const [wasmBinary,data,db]=await Promise.all([load(stackSwitch?'fast.bin':'game.bin'),load('levels.bin'),openStore()]);
  const slots=(await checkpoint(db)).map(entry=>({
    key:entry.key||'game', label:entry.label||'ChaosReview · Human troubadour'
  }));
  const choice=await new Promise(resolve=>{
    configure=resolve;
    postMessage({setup:true,slots});
  });
  const key=choice.resume || crypto.randomUUID();
  const record=choice.resume ? await checkpoint(db,key) : null;
  if (choice.resume && !record) throw Error('This game has already ended.');
  // The first browser build saved just the files under a fixed name.
  const saved=record?.files ?? record;
  const {name,pet}=saved ? {name:record.name||'ChaosReview'} : choice;
  tell(saved?'Restoring your game…':'Opening the dungeon…');
  await startGame({wasmBinary,data,saved,name,pet,onFrame,onFail:fail,
    async onFinish(frame,files,fs) {
      exited=true;
      let chronicle;
      if (!files && fs.readdir('/run').includes('reveal.json')) {
        const reveal=JSON.parse(fs.readFile('/run/reveal.json',{encoding:'utf8'}));
        chronicle=['NyarlatHack', 'Turn '+reveal.final_turn,'',...reveal.lines].join('\n');
      }
      if (files) await checkpoint(db,key,{key,name,files,label:(title||name)+' · '+position});
      else if (saved) await checkpoint(db,key,null);
      db.close();
      postMessage({frame:{...frame, ended:true, saved:!!files, chronicle}});
    }
  });
}
boot().catch(fail);
