'use strict';
// Native stack switching avoids expanding every possible calling function.
// Select the runtime before loading either module. Both use the same save format.
const stackSwitch=typeof WebAssembly.Suspending==='function' && typeof WebAssembly.promising==='function';
importScripts(stackSwitch?'fast.js':'engine.js','screen.js','director.js','run.js');

let resolveInput, exited = false;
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
  const position = Number.isInteger(data) && data > 256 && data < 256 + 21*80 && (data-256)%80 !== 0;
  if (!resolveInput || (!position && (typeof data !== 'string' || data.length !== 1))) return;
  const accept = resolveInput;
  resolveInput = null;
  accept(data);
};
function onFrame(frame) {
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
function checkpoint(db, files) {
  return new Promise((resolve,reject)=>{
    const tx=db.transaction('saves',files===undefined ? 'readonly' : 'readwrite');
    const store=tx.objectStore('saves');
    const op=files===undefined ? store.get('game') : files ? store.put(files,'game') : store.delete('game');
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
  const saved=await checkpoint(db);
  tell(saved?'Restoring your game…':'Opening the dungeon…');
  await startGame({wasmBinary,data,saved,onFrame,onFail:fail,
    async onFinish(frame,files,fs) {
      exited=true;
      let chronicle;
      if (!files && fs.readdir('/run').includes('reveal.json')) {
        const reveal=JSON.parse(fs.readFile('/run/reveal.json',{encoding:'utf8'}));
        chronicle=['NyarlatHack', 'Turn '+reveal.final_turn,'',...reveal.lines].join('\n');
      }
      await checkpoint(db,files);
      db.close();
      postMessage({frame:{...frame, ended:true, saved:!!files, chronicle}});
    }
  });
}
boot().catch(fail);
