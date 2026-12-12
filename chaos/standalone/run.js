// One game instance per worker. Only the engine interprets a key or changes the dungeon.
function startGame({wasmBinary, data, saved, onFrame, onFinish, onFail}) {
  const screen = new Screen();
  // Character and ward help are already in the browser. Only consume
  // these two exact, new-game notices. Stop for any real game message.
  const greeting = saved ? [] : [
    'Hello ChaosReview, welcome to dNetHack! You are a neutral male human Troubadour.--More--',
    'Press Ctrl^W or type #ward to engrave a warding sign.--More--'
  ];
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
    Object.assign(m.ENV, {
      MAIL:'/dev/null', TERM:'xterm', HOME:'/play', USER:'player', NYARLATHACK_RUN_DIR:'/run',
      NYARLATHACK_OBSERVATIONS:'1', NYARLATHACK_NEXT_USE_ADMIT:'1',
      NETHACKOPTIONS:'name:ChaosReview,role:Brd,race:human,gender:male,align:neutral,' +
        'pettype:dog,windowtype:tty,!news,!legacy,time,!splash_screen,!perm_invent,!autopickup,!mail,vt_tiledata'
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
    director = new Director(fs, !!saved);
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
    async nextKey() {
      await director.tick();
      const frame = readScreen();
      if (frame.input===10 && greeting.length) {
        const text=frame.lines.slice(0,22).join(' ').replace(/\s+/g,' ').trim();
        if (text===greeting[0]) {
          greeting.shift();
          return 32;
        }
      }
      if (frame.input===1) {
        greeting.length=0;
        frame.journal=director.journal;
      }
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
      onFinish(frame, saved ? files : null, fs);
    }
  });
}
