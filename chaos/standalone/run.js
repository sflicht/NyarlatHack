// A recovery row covers the work *after* a key up to the next input prompt.
// Record the engine's real clock and random device reads, including reseeds.
// Never replace the worker's clock, Web Crypto or the engine's RNG.
class ReplayMismatch extends Error {}
class InputLog {
  constructor(rows=[]) {
    this.rows=rows;
    this.index=0;
    this.begin();
  }

  begin(key) {
    this.row=this.replaying ? this.rows[this.index] : {key,times:[],random:[]};
    if (!Array.isArray(this.row?.times) || !Array.isArray(this.row.random) ||
        this.row.key!==key || !this.row.random.every(block=>block instanceof Uint8Array))
      throw new ReplayMismatch('Invalid recovery data');
    this.time=this.reads=0;
  }

  get replaying() { return this.index<this.rows.length; }

  clock(now) {
    if (this.replaying) {
      const value=this.row.times[this.time++];
      if (!Number.isFinite(value)) throw new ReplayMismatch('Missing clock reading');
      return value;
    }
    const value=now();
    this.row.times.push(value);
    return value;
  }

  observeRandom(fs) {
    const device=fs.getDevice(fs.lookupPath('/dev/urandom').node.rdev).stream_ops;
    const read=device.read;
    device.read=(stream,bytes,offset,length,pos)=>{
      if (this.replaying) {
        const block=this.row.random[this.reads++];
        if (block?.length!==length) throw new ReplayMismatch('Random read changed');
        bytes.set(block,offset);
        return length;
      }
      const size=read(stream,bytes,offset,length,pos);
      // Emscripten can pass a signed HEAP8 view. Copy only this read.
      this.row.random.push(new Uint8Array(bytes.subarray(offset,offset+size)));
      return size;
    };
  }

  // A checksum detects damaged inputs and a changed engine or prompt. Check
  // every boundary before forwarding another key, even in a multi-key command.
  check(frame) {
    const row=this.row;
    let hash=2166136261;
    const text=JSON.stringify([row.key,row.times,frame]);
    for (let i=0;i<text.length;i++) hash=Math.imul(hash^text.charCodeAt(i),16777619);
    for (const block of row.random)
      for (const byte of block) hash=Math.imul(hash^byte,16777619);
    if (this.replaying && (row.hash!==hash || this.time!==row.times.length || this.reads!==row.random.length))
      throw new ReplayMismatch('The restored prompt did not match');
    row.hash=hash;
    this.index++;
  }
}

// Only things visible to the player. A slot alone can be reused, and the
// same item can rust or gain enchantment. Ignore stacks and ambiguous names.
function held(line) {
  const match=line.match(/^([a-zA-Z]) - (?:a|an|the) (.+?) \(weapon in (?:hand|claw)s?\)/);
  if (!match || / called /.test(match[2])) return;
  return match[1]+':'+match[2].replace(/^(?:(?:blessed|uncursed|cursed|rusty|corroded|burnt|rotted|very|thoroughly|[+-]\d+) )+/,'');
}

// Rebuilt from verified prompts after a crash. Only the small, per-character
// state crosses a manual save. No clock, random draws or extra input rows.
class Habits {
  constructor(base) {
    this.state=base ? {...base,recent:[...base.recent],check:base.check && {...base.check}} : {recent:[]};
  }

  see({input,arg,lines,echo},key,turn,awake) {
    const s=this.state;
    const top=lines[0].trim();
    const count=this.prefix;
    this.prefix=input===1 ? arg : undefined;
    // The engine cancels an entire count that begins with zero.
    if (this.cancelled || (count===0 && key==='0')) {
      this.cancelled=input===1 && /^[0-9]$/.test(key);
      return;
    }
    const selecting=this.wield;
    this.wield=(input===6 && top.startsWith('What do you want to wield?')) ||
      (selecting && input===8);
    if (input!==8) this.inventory=false;
    else if (count===0 && key==='i' && top.startsWith('Inventory:')) this.inventory=true;
    if (echo?.[1] || echo?.[4]) s.visited=true;
    if (echo) this.low=echo[3]<35;
    if (input===1) this.turn=turn;
    if (lines[23].includes('HP:')) this.hallucinating=/\b(?:Hallu|Hal|Hl)\b/.test(lines[23]);
    if (!this.turn || this.hallucinating) return;
    const listening=awake || s.visited || this.low;

    // Learn the requested count, never elapsed turns (speed changes that).
    // Speak only after returning directly to an empty command prompt.
    if (key==='s' && count!==undefined && count<=200 && this.prefix===0 &&
        !s.finished && lines.slice(0,22).every(line=>!line.trim())) {
      if (s.spoken && count!==s.number) {
        s.finished=true;
        if (listening) return {voice:count<s.number ? 'You stop. Your teeth keep counting to '+s.number+'.'
          :'At '+s.number+' the other voice stops. You go on alone.'};
      }
      s.times=count>=3 ? (count===s.number ? s.times+1 : 1) : 0;
      s.number=count;
      if (listening && s.times>=3 && !s.spoken) {
        s.spoken=true;
        return {voice:'At '+count+', both of you stop counting.'};
      }
    }

    // Learn from confirmations, including swaps and the touch picker. Wait
    // until the player looks in their own bag to decide which item is ours.
    if (!s.check && (input===1 || input===10)) {
      const choice=(selecting && key===top[0]) || (count===0 && key==='x');
      const id=choice && held(top);
      if (id && id!==s.hand) {
        s.hand=id;
        s.recent.push(id);
        if (s.recent.length>6) s.recent.shift();
      } else if (/^You (?:now wield |are empty handed)/.test(top) || (choice && /\(wielded\)/.test(top))) {
        s.hand=undefined;
      }
    }
    if (!this.inventory || !listening || !s.hand || s.check?.looks>=3) return;
    const item=lines.map(line=>line.trim()).find(line=>held(line)===s.hand);
    if (!item) return;
    this.inventory=false; // one look per open, regardless of paging
    if (!s.check) {
      if (s.recent.filter(id=>id===s.hand).length<3) return;
      s.recent=[];
      s.check={turn:this.turn,looks:0};
    }
    if (s.check.turn!==this.turn) return;
    s.check.looks++;
    if (s.check.looks===1) return {item};
    if (s.check.looks===3) return {insist:item};
  }
}

// One game instance per worker. Only the engine interprets a key or changes the dungeon.
function startGame({wasmBinary, data, saved, name="ChaosReview", pet="", log, onFrame, onFinish, onFail}) {
  const screen = new Screen();
  // A player name must be one option value and one safe save-file component.
  if (!/^[a-zA-Z][a-zA-Z0-9_]{0,19}$/.test(name) || !['','dog','cat','none'].includes(pet))
    throw Error('Invalid character settings');
  let fs, director, bytes = [], stderr = '';
  const output = c => {
    if (c == null) return;
    if (c === 10) bytes.push(13);
    bytes.push(c);
  };
  function readScreen() {
    screen.feed(new Uint8Array(bytes));
    bytes = [];
    return screen.frame();
  }
  function setup(m) {
    fs = m.FS;
    log?.observeRandom(fs);
    Object.assign(m.ENV, {
      MAIL:'/dev/null', TERM:'xterm', HOME:'/play', USER:'player', NYARLATHACK_RUN_DIR:'/run',
      NYARLATHACK_OBSERVATIONS:'1', NYARLATHACK_NEXT_USE_ADMIT:'1',
      NETHACKOPTIONS:'name:'+name+','+(pet?'pettype:'+pet+',':'')+
        'windowtype:tty,!news,!legacy,time,!splash_screen,!perm_invent,!autopickup,!mail,vt_tiledata'
    });
    fs.mkdir('/run', 0o700);
    fs.mkdir('/play', 0o700);
    fs.chdir('/play');
    fs.mkdir('save');
    fs.mkdir('dumplog');
    fs.writeFile('nhdat', data);
    for (const name of ['perm','record','logfile','xlogfile','livelog']) fs.writeFile(name,'');
    for (const [path, contents] of Object.entries(saved || {})) {
      if (!/^\/(run|play\/save)\/[\w.-]+$/.test(path)) throw Error('Invalid save entry');
      fs.writeFile(path,contents,{mode:0o600});
    }
    // An interrupted game must replay the same offers through its next save.
    // Only the first input row needs to identify the selection rule.
    if (log && !log.replaying) {
      log.row.market=2;
      log.row.itemTiles=true;
      log.row.skillProgress=true;
    } else if (log && !log.row.itemTiles) {
      m.ENV.NYARLATHACK_LEGACY_TILES='1';
    }
    // Old recovery logs include a checksum of each original skill menu.
    if (!log || log.row.skillProgress) m.ENV.NYARLATHACK_SKILL_PROGRESS='1';
    director = new Director(fs, !!saved, !!log && !log.row.market);
    fs.init(null, output, c => {
      if (c === 10) {console.warn(stderr); stderr = '';}
      else if (c != null) stderr += String.fromCharCode(c);
    });
  }
  function snapshot() {
    const files = {};
    for (const dir of ['/play/save','/run']) {
      for (const name of fs.readdir(dir)) {
        if (name === '.' || name === '..') continue;
        const path = dir + '/' + name;
        if (fs.isFile(fs.stat(path).mode)) files[path] = fs.readFile(path);
      }
    }
    return files;
  }
  return createHack({
    wasmBinary, arguments:[], preRun:[setup],
    instantiateWasm:log && ((imports,receive)=>{
      const now=imports.env.emscripten_date_now;
      imports.env.emscripten_date_now=()=>log.clock(now);
      WebAssembly.instantiate(wasmBinary,imports)
        .then(({instance,module})=>receive(instance,module)).catch(onFail);
      return {};
    }),
    async nextKey() {
      await director.tick();
      const frame = readScreen();
      if (frame.input===1) frame.journal=director.journal;
      if (frame.input===6 && director.invoice) frame.market=director.offer;
      const key = await onFrame(frame,fs);
      if (typeof key === 'number') {
        if (frame.input !== 3) throw Error('Map is not selecting a position');
        return key;
      }
      return key === '\r' ? 10 : key.charCodeAt(0);
    },
    onAbort:onFail,
    onExit(status) {
      const frame = readScreen();
      if (status) return onFail(Error(frame.lines.filter(Boolean).join(' ') || 'Game exited with code '+status));
      const files = snapshot();
      const saved = Object.keys(files).some(path=>path.startsWith('/play/save/') && files[path].length);
      onFinish(frame, saved ? files : null, fs, director.latest);
    }
  });
}
