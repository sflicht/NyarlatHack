'use strict';
// Native stack switching avoids expanding every possible calling function.
// Select the runtime before loading either module. Both use the same save format.
const stackSwitch=typeof WebAssembly.Suspending==='function' && typeof WebAssembly.promising==='function';
importScripts(stackSwitch?'fast.js':'engine.js','screen.js','director.js','run.js');

let resolveInput, configure, exited=false, failed=false, onMismatch;
const tell = message => postMessage({message});
async function fail(error) {
  if (failed) return;
  failed=true;
  console.error(error);
  let failure='Could not run the game. Reload to retry. Your last successful save stays in this browser.';
  if (error instanceof ReplayMismatch) {
    failure='Could not verify the interrupted game. The recovery data is still in this browser.';
    if (onMismatch) {
      try {
        await onMismatch();
        failure='Could not verify the interrupted game. Reload to use your last manual save.';
      } catch (err) { console.error(err); }
    }
  } else if (error?.name==='QuotaExceededError') {
    failure='The browser is out of space. Free some space and reload to resume the last recorded turn.';
  }
  postMessage({failure});
  self.close();
}
self.onunhandledrejection = e => {
  if (exited && e.reason?.name === 'ExitStatus' && e.reason.status === 0) e.preventDefault();
  else fail(e.reason);
};
function validKey(data) {
  const position = Number.isInteger(data) && data > 256 && data < 256 + 21*80 && (data-256)%80 !== 0;
  return position || (typeof data==='string' && data.length===1);
}
self.onmessage = ({data}) => {
  if (configure && data?.character) {
    configure(data.character);
    configure=null;
    return;
  }
  if (!resolveInput || !(validKey(data) || data?.foresee || data?.wake)) return;
  const accept = resolveInput;
  resolveInput = null;
  accept(data);
};

// The original string keys are full engine saves. A second string holds the
// recovery label. Array keys [slot, sequence] let us append just one input and
// list the characters without fetching every key played in every game.
const lastDream='last-dream';
const recoveryKey=key=>'recovery:'+key;
const inputRange=key=>IDBKeyRange.bound([key,0],[key,Infinity]);
function openStore() {
  return new Promise((resolve,reject)=>{
    const request=indexedDB.open('NyarlatHack',1);
    request.onupgradeneeded=()=>request.result.createObjectStore('saves');
    request.onsuccess=()=>resolve(request.result);
    request.onerror=()=>reject(request.error);
  });
}
function checkpoint(db,operation,mode='readwrite') {
  return new Promise((resolve,reject)=>{
    const tx=db.transaction('saves',mode);
    tx.onabort=()=>reject(tx.error);
    try {
      const op=operation(tx.objectStore('saves'));
      tx.oncomplete=()=>resolve(op?.result);
    } catch (err) {
      tx.abort();
      reject(err);
    }
  });
}
function characters(records) {
  const slots=new Map();
  for (const entry of records) {
    const key=entry.key||'game';
    if (entry.failed || slots.get(key)?.interrupted) continue;
    slots.set(key,{key,label:entry.label||'ChaosReview · Human troubadour',
      interrupted:!!entry.count,updated:entry.updated||0});
  }
  return [...slots.values()].sort((a,b)=>b.updated-a.updated);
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
  const db=await openStore();
  const records=await checkpoint(db,s=>s.getAll(IDBKeyRange.upperBound([],true)),'readonly');
  const choice=await new Promise(resolve=>{
    configure=resolve;
    postMessage({setup:true,slots:characters(records)});
  });
  if (choice.resume===lastDream) {
    db.close();
    const memory=records.find(r=>r.key===lastDream);
    if (!memory) throw Error('Dream unavailable');
    return postMessage({frame:{ended:true,dream:memory.dream,chronicle:memory.chronicle}});
  }
  // Release the other characters' files before allocating the dungeon.
  records.length=0;
  if (choice.dream) {
    db.close();
    return play(null,null,choice);
  }
  const key=choice.resume || crypto.randomUUID();
  // Keep two open tabs from advancing the same character independently.
  await navigator.locks.request('NyarlatHack:'+key,{ifAvailable:true},async lock=>{
    if (!lock) return postMessage({failure:'This character is open in another tab. Close it and reload.'});
    await play(db,key,choice);
  });
}
async function play(db,key,choice) {
  // Restored browser tabs need only the character picker. Unpack the
  // engine once someone starts playing and holds the character lock.
  tell('Loading dungeon…');
  const [wasmBinary,data]=await Promise.all([load(stackSwitch?'fast.bin':'game.bin'),load('levels.bin')]);
  const get=k=>checkpoint(db,s=>s.get(k),'readonly');
  let {dream}=choice;
  let record=choice.resume && await get(key);
  const meta=choice.resume && await get(recoveryKey(key));
  const recovery=meta && !meta.failed ? meta : null;
  // A fixed, first-party playtest save. Never import a user-supplied
  // URL or replace progress made since this character was started.
  if (key==='hilda' && !record && !meta) {
    const files=JSON.parse(new TextDecoder().decode(await load('hilda.bin')));
    for (const path of Object.keys(files))
      files[path]=Uint8Array.from(atob(files[path]),c=>c.charCodeAt(0));
    record={key,name:'Hilda',label:'Hilda · Depth 25',files};
    await checkpoint(db,s=>s.add(record,key));
  }
  if (choice.resume && !record && !recovery) throw Error('This game has already ended.');
  // The first browser build saved just the files under a fixed name.
  const saved=dream?.saved ?? record?.files ?? record;
  const {name,pet}=dream || recovery || (saved ? {name:record.name||'ChaosReview'} : choice);
  let label=recovery?.label || record?.label || name;
  tell(dream?'Entering the Dreamlands…':recovery?'Recovering '+label+'…':saved?'Restoring your game…':'Opening the dungeon…');
  if (recovery && saved) onMismatch=()=>checkpoint(db,s=>s.put({...meta,failed:true},recoveryKey(key)));
  const rows=dream ? dream.rows : recovery ? await checkpoint(db,s=>s.getAll(inputRange(key)),'readonly') : [];
  if (recovery && (!rows.length || rows.length!==recovery.count)) throw new ReplayMismatch('Incomplete recovery');
  const log=new InputLog(rows);
  const habits=new Habits(record?.habits);
  let pending=[],started=!!recovery,branch,turn=0;
  // Keep a single decision across saves. Its base is an engine snapshot,
  // never the enclosing save record or another dream.
  let vision=meta?.vision ?? record?.vision;
  let memory=vision ? undefined : record?.dream;
  const labelRow=()=>({key,name,pet,label,count:log.index,updated:Date.now(),vision});

  // The live engine becomes the dream. The last verified prompt on disk
  // stays untouched. On waking we throw the engine away and recover there.
  let origin;
  async function wake(last) {
    const won=last?.event==='death' && last.phase==='result' && last.detail==='ascended';
    const result={ended:true};
    if (origin) {
      if (won) vision.ascended=last.turn || turn;
      // A crash before this optional update still leaves the dream spent.
      try { await checkpoint(db,s=>s.put(origin,recoveryKey(key))); }
      catch (error) { console.warn('Dream trail unavailable',error); }
      result.returnTo=key;
      db.close();
      done();
    } else if (won) result.counterfeit=true;
    postMessage({frame:result});
    self.close();
    return new Promise(()=>{}); // never resume a discarded engine
  }

  async function onFrame(frame) {
    const replaying=log.replaying;
    log.check(frame);
    const level=()=>frame.lines[23].split(/\s+\$| HP:/)[0].trim();
    const previousTurn=turn;
    const clock=frame.lines[23].match(/\bT:(\d+)/)?.[1];
    if (clock) turn=Number(clock);
    const habit=!dream && habits.see(frame,log.row.key,clock ? turn : 0,turn>vision?.turn);
    // The first playable Astral turn outranks an earlier market or hunt.
    // Use the visible status row, never the dungeon's hidden map.
    if (!dream && !vision && clock && turn>0 && turn>=previousTurn && !branch?.astral && !memory?.astral) {
      const command=frame.input===1 && !frame.arg;
      const astral=command && frame.lines[23].startsWith('Astral Plane ');
      const hound=command && frame.echo?.[1] && !branch && !memory;
      if (astral || hound || frame.market) branch={count:log.index,turn,astral,
        label:astral?'Astral Plane':hound?'The echo hound':'The '+frame.market.name};
    }
    if (log.replaying) {
      if (log.index%64===0) tell((dream?'Dreaming':'Recovering')+' · '+log.index+' of '+rows.length+' inputs');
      const next=rows[log.index]?.key;
      if (!validKey(next) || (typeof next==='number' && frame.input!==3))
        throw new ReplayMismatch('Invalid recovery input');
      log.begin(next);
      return next;
    }
    onMismatch=null;
    if (replaying) rows.length=0;
    if (dream) {
      frame.remaining=64-(turn-dream.turn);
      // Menus may obscure the status line. A command with the clock
      // disabled or wrapped can no longer prove the dream is in bounds.
      if (frame.remaining<=0 || turn<previousTurn || (frame.input===1 && !clock)) {
        return wake();
      }
      if (origin && frame.input===1 && !frame.arg && clock && frame.cursor) {
        const offset=turn-vision.turn;
        if (offset>=0 && offset<64) vision.path[offset]=[level(),...frame.cursor];
      }
    } else if (!replaying) {
      pending.push(log.row);
      const inGame=/\bHP:/.test(frame.lines[23]);
      if (inGame && (!started || frame.input===1)) {
        const title=frame.lines[22].split(/\s+St:/)[0].trim();
        label=(title||name)+' · '+frame.lines[23].split(' ')[0]+(clock?' · Turn '+clock:'');
      }
      // Leave no slots for abandoned character creation menus. Commit the
      // first real screen and all subsequent prompts before showing them.
      if (started || inGame) {
        await checkpoint(db,s=>{
          if (!started && meta?.failed) s.delete(inputRange(key));
          for (const [i,row] of pending.entries()) s.add(row,[key,log.index-pending.length+i]);
          s.put(labelRow(),recoveryKey(key));
        });
        pending=[];
        started=true;
      }
    }
    if (key) frame.slot=key; // per-character controls, outside the replay checksum
    if (habit) frame.habit=habit;
    if (!dream && vision) frame.vision=vision;
    if (!dream && !vision && started && clock && turn>0 && turn>=previousTurn &&
        ((frame.input===1 && !frame.arg) || frame.market)) frame.canDream=true;
    for (;;) {
      postMessage({frame});
      const next=await new Promise(resolve=>{resolveInput=resolve;});
      if (next.wake && dream) return wake();
      if (next.foresee && frame.canDream) {
        // Debit before displaying a single future turn. No keys from this
        // point are appended to the real character's input log.
        vision={turn,level:level(),path:[]};
        origin=labelRow();
        await checkpoint(db,s=>s.put(origin,recoveryKey(key)));
        dream=vision;
        delete frame.canDream;
        delete frame.habit;
        frame.remaining=64;
      } else if (validKey(next)) {
        if (origin && frame.market && turn===vision.turn && (next==='y' || next==='n'))
          vision.reply={stall:frame.market.name,yes:next==='y'};
        log.begin(next);
        return next;
      }
    }
  }
  let done;
  const ended=new Promise(resolve=>{done=resolve;});
  await startGame({wasmBinary,data,saved,name,pet,log,onFrame,onFail:fail,
    async onFinish(frame,files,fs,last) {
      exited=true;
      if (log.replaying) return fail(new ReplayMismatch('Replay ended early'));
      // Only a native final result can award a dream ascension.
      if (dream) return wake(files ? null : last);
      let chronicle;
      if (branch) {
        // A missing or unreadable dream must never undo a real death.
        try {
          const range=IDBKeyRange.bound([key,0],[key,branch.count-1]);
          const prefix=await checkpoint(db,s=>s.getAll(range),'readonly');
          if (prefix.length===branch.count) memory={...branch,rows:prefix,name,pet,saved};
        } catch (error) { console.error(error); }
      }
      if (!files && fs.readdir('/run').includes('reveal.json')) {
        const reveal=JSON.parse(fs.readFile('/run/reveal.json',{encoding:'utf8'}));
        const lines=['NyarlatHack','Turn '+reveal.final_turn,'',...reveal.lines];
        if (reveal.admitted>reveal.delivered) lines.push(
          '“Delivered” counts confirmed encounters, including offers you declined.',
          'Timed rules can take effect without a record of changing a move.');
        chronicle=lines.join('\n');
      }
      const commit=dream=>checkpoint(db,s=>{
        s.delete(inputRange(key));
        s.delete(recoveryKey(key));
        if (files) s.put({key,name,files,label,dream,vision,habits:habits.state,updated:Date.now()},key);
        else {
          s.delete(key);
          if (dream) s.put({key:lastDream,label:'Dream · '+name+' · '+dream.label,
            dream,chronicle},lastDream);
        }
      });
      // IndexedDB aborts the entire transaction on a quota error. Give
      // the real save or ending priority over retaining a spare timeline.
      try { await commit(memory); }
      catch (error) {
        if (!memory || error.name!=='QuotaExceededError') throw error;
        await commit();
      }
      db.close();
      done();
      const victory=!files && last?.event==='death' && last.phase==='result' && last.detail==='ascended';
      postMessage({frame:{...frame,ended:true,saved:!!files,chronicle,dream:files?undefined:memory,
        victory,vision,finalTurn:last?.turn}});
    }
  });
  await ended;
}
boot().catch(fail);
