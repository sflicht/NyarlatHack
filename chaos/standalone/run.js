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
    if (log && !log.replaying) log.row.market=2;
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
