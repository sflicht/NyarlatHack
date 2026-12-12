// Render only what the game printed. All choices, including menus, go back as keys.
const $ = id => document.getElementById(id);
const map = $('map'), terminal = $('terminal'), panel = $('panel'), keyboard = $('keyboard');
const atlas = new Image();
atlas.src = '/atlas.png';
let ids, frame, busy = false, overview = false, textView = false, retry;
let center, unit, anchor;
const arrows = ['y','k','u','h','.','l','b','j','n'];
const color = ['#a1b3d0','#ef8172','#92d08a','#e4bb76','#8ba9fa','#dc98e8','#79d5d5','#faf1db'];

function button(parent, label, key, hotkey = false) {
  const b = document.createElement('button');
  b.textContent = label;
  if (key) b.dataset.key = key;
  if (hotkey) {
    const k = document.createElement('kbd');
    k.textContent = key;
    b.append(k);
  }
  parent.append(b);
  return b;
}

function sprite(ctx, index, x, y, size) {
  ctx.drawImage(atlas, (index % 32)*16, Math.floor(index/32)*16, 16, 16, x, y, size, size);
}

// A tiny pixel-art frontispiece for the game's first choice.
function entrance() {
  const c = $('scene').getContext('2d');
  function rect(x,y,w,h,fill) { c.fillStyle = fill; c.fillRect(x,y,w,h); }
  c.imageSmoothingEnabled = false;
  const dark = '#0b111c', stone = '#233445', light = '#405167';
  for (let y=0; y<76; y++) {
    const half = 6 + Math.floor(37*Math.sqrt(Math.min(1,y/35)));
    rect(112-half, y, half*2, 1, 'hsl(205 32% ' + (20+y*0.42) + '%)');
  }
  for (let y=-11; y<=11; y++) {
    const r = Math.round(Math.sqrt(126-y*y));
    rect(112-r,26+y,r*2,1,'#ffdc95');
    if (y<9) rect(114-r,23+y,r*2,1,'#334c62');
  }
  for (let i=0; i<60; i++) rect(83+i*17%61,12+i*i*5%34,1,1,'#bccac5');
  for (let i=0; i<82; i++) {
    const top = 47 + Math.round(7*Math.cos(i/8)+4*Math.sin(i/3)+i*3%7);
    rect(71+i,top,1,76-top,'#263a4d');
    const near = 60 + Math.round(6*Math.sin(i/6)+i*13%5);
    rect(71+i,near,1,76-near,'#111f30');
  }
  for (let side=0; side<2; side++) {
    c.save();
    if (side) { c.translate(224,0); c.scale(-1,1); }
    for (let y=0; y<76; y++) {
      const edge = Math.floor(112 - 42*Math.sqrt(Math.min(1,y/38)));
      rect(54,y,edge-54,1,dark);
      rect(edge-12,y,11,1,stone);
      rect(edge-3,y,2,1,light);
      if (y%8===0) rect(edge-12,y,12,1,dark);
    }
    for (let i=0; i<6; i++) {
      const x=24+i*5, y=32+(i*17)%20;
      rect(x,y,7,80-y,dark);
      rect(x,y,7,1,stone);
    }
    for (let i=0; i<4; i++) {
      const y = 40+i*10;
      rect(52,y,18,9,stone); rect(65,y,4,9,light);
      rect(52,y,5,9,'#192531');
    }
    for (let y of [37,40,73,77]) {
      rect(48,y,25,3,stone); rect(48,y,25,1,light);
    }
    rect(57,56,6,3,'#ac6740'); rect(59,58,2,6,'#734332');
    for(let i=0; i<7; i++) rect(58+Math.floor(i/4),55-i,5-i%3,1,i<4?'#ffe295':'#ee914a');
    const glow=c.createRadialGradient(60,54,0,60,54,28);
    glow.addColorStop(0,'#ffaa464d'); glow.addColorStop(1,'#fda34900');
    rect(29,23,62,62,glow);
    c.restore();
  }
  for (let j=0; j<4; j++) {
    const x=32+10*j;
    rect(x,80+j*4,224-x*2,4,dark);
    rect(x,80+j*4,224-x*2,1,j===0?'#75828a':stone);
  }
  sprite(c, ids.hero, 93, 56, 24);
  sprite(c, ids.pet, 118, 63, 16);
}

function draw() {
  if (!frame || !map.clientWidth) return;
  if (textView) {
    // The original screen is 80 columns wide. On a phone, keep the
    // cursor in view without moving the surrounding controls.
    const mark=terminal.querySelector('mark');
    for (const [offset,size,scroll] of [['offsetLeft','clientWidth','scrollLeft'],['offsetTop','clientHeight','scrollTop']]) {
      const pos=mark[offset]-terminal[scroll];
      if (pos<14 || pos>terminal[size]-20) terminal[scroll]=mark[offset]-terminal[size]/2;
    }
    return;
  }
  const {tiles, cursor} = frame;
  const w = map.width = map.clientWidth, h = map.height = map.clientHeight;
  const height = h - $('message').offsetHeight;
  const mid = height / 2;
  const ctx = map.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  const glow = ctx.createRadialGradient(w/2,mid,0,w/2,mid,Math.max(w,h)*0.64);
  glow.addColorStop(0,'#243443'); glow.addColorStop(0.6,'#111b26'); glow.addColorStop(1,'#0a1019');
  ctx.fillStyle = glow; ctx.fillRect(0,0,w,h);
  const visible = tiles.filter(t=>t[3]!==' ');
  if (!visible.length) return;
  const onCursor = visible.find(t=>t[0]===cursor[0] && t[1]===cursor[1]);
  const hero = visible.find(t=>ids['t'+t[2]]===ids.hero && t[3]==='@');
  center = onCursor || hero || center || visible[0];
  const xs=visible.map(t=>t[0]), ys=visible.map(t=>t[1]);
  const left=Math.min(...xs), right=Math.max(...xs), top=Math.min(...ys), bottom=Math.max(...ys);
  const fit = Math.floor(Math.min((w-12)/(right-left+1), (height-12)/(bottom-top+1)));
  const preferred = w<550 || h<450 ? 32 : w>1100 ? 56 : 48;
  unit = overview ? Math.max(2,Math.min(32,fit)) : preferred;
  function axis(lo, hi, focus, span) {
    // Center a small room. Pan only once the explored area fills this axis.
    const radius = (span-12)/unit/2 - 0.5;
    if (hi-lo <= 2*radius) return (lo+hi)/2;
    return Math.max(lo+radius, Math.min(focus,hi-radius));
  }
  anchor = [
    Math.round(w/2 - (axis(left,right,center[0],w)+0.5)*unit),
    Math.round(mid - (axis(top,bottom,center[1],height)+0.5)*unit),
  ];
  const u=unit;
  for (const [x,y,t,g,bg,fg] of visible) {
    const a=anchor[0]+x*u, b=anchor[1]+y*u;
    const id=ids['t'+t] ?? ids[g];
    const active=center[0]===x && center[1]===y;
    const shade=(x*19+y*11+x*y)%5;
    ctx.fillStyle='#1c2732'; ctx.fillRect(a,b,u,u);
    ctx.fillStyle=['#394756','#414f5b','#3e4b58','#3a4956','#3c4d59'][shade];
    ctx.fillRect(a,b,u-1,u-1);
    ctx.fillStyle='#ffffff0d'; ctx.fillRect(a+2,b,u-5,2);
    ctx.fillStyle='#18202a33'; ctx.fillRect(a+shade*3,b+u-5,Math.ceil(u/4),2);
    if (id === ids.hero || bg===4) {
      ctx.fillStyle=bg===4?'#245777':'#8c6744'; ctx.fillRect(a+1,b+1,u-2,u-2);
    }
    if (id!==undefined) sprite(ctx,id,a,b,u);
    else {
      ctx.fillStyle=color[fg%8]||'#fff';
      ctx.textAlign='center'; ctx.font='bold '+Math.round(u*.75)+'px monospace';
      ctx.fillText(g,a+u/2,b+u*.76);
    }
    if (bg!=null && id!==ids.hero) {
      ctx.fillStyle=color[bg%8]; ctx.fillRect(a+u*.19,b+u*.89,u*.62,Math.max(2,u*.06));
    }
    if (active || id===ids.hero) {
      ctx.strokeStyle=active?'#ffe4a0':'#bd9461'; ctx.lineWidth=u>16?2:1;
      ctx.strokeRect(a+1,b+1,u-2,u-2);
    }
  }
}

function stats(line, name) {
  const target=$('stats');
  target.replaceChildren();
  const turn = line.match(/\bT:(\d+)/)?.[1] || '';
  const depth = line.split(/\s+\$| HP:/)[0].replace('Dlvl:', 'Depth ');
  $('where').textContent=turn ? depth+'  ·  Turn '+turn : '';
  if (!turn) return;
  for (const [,label,value,max] of line.matchAll(/(HP|Pw):(-?\d+)\((\d+)\)/g)) {
    const block=document.createElement('div');
    block.className='gauge '+label.toLowerCase();
    const title=document.createElement('div'); title.className='row';
    const desc=document.createElement('span'); desc.textContent=label==='HP'?'Health':'Power';
    title.append(desc, value+' / '+max);
    const meter=document.createElement('meter');
    meter.max=Number(max)||1; meter.value=Number(value); meter.setAttribute('aria-label',desc.textContent);
    block.append(title,meter); target.append(block);
  }
  const summary = document.createElement('div'); summary.className='summary';
  summary.textContent=depth+' · T'+turn;
  const rest = document.createElement('small');
  const attributes=name.replace(/^.*? St:/,'St:').replace(/\s+/g,' ');
  const details=line.split(/T:\d+/)[0].replace(/(HP|Pw):-?\d+\(\d+\)/g,'')
    .replace(depth,'').replace(/^Dlvl:\d+/,'').trim().replace(/\s+/g,' ');
  rest.textContent=attributes+'\n'+details;
  const effects = line.split(/T:\d+/)[1]?.trim();
  if (effects) {
    const alert = document.createElement('strong');
    alert.textContent=effects;
    target.append(alert);
  }
  target.append(summary, rest);

}

function menu(lines) {
  panel.replaceChildren();
  const inventory=lines.some(s=>s.trimStart().startsWith('Inventory:'));
  for (const line of lines) {
    const item=line.match(/^\s*(\S)\s+([-+#])\s+(.+)/);
    if (item && !inventory) {
      const b=button(panel,'',item[1]);
      const k=document.createElement('kbd'); k.textContent=item[1];
      b.append(k,(item[2]==='+'?'✓ ':'')+item[3]);
    } else {
      const div=document.createElement('div');
      div.textContent=line.trim();
      if (div.textContent && !item && line.trim().length<32) div.className='heading';
      panel.append(div);
    }
  }
  panel.scrollTop=0;
}

function render() {
  const {lines, tiles, cursor, ended}=frame;
  const full=lines.map(s=>Array.from(s.padEnd(80)));
  for (const [x,y,,g] of tiles) full[y][x]=g;
  const raw=full.map(r=>r.join('')).join('\n');
  const pos=cursor[1]*81+cursor[0];
  const mark=document.createElement('mark'); mark.textContent=raw[pos]||' ';
  terminal.replaceChildren(raw.slice(0,pos),mark,raw.slice(pos+1));
  const entry=!textView && lines[0].includes('Pick the inheritance') && lines.some(s=>s.includes('No past inheritance'));
  $('entry').hidden=!entry;
  $('play').hidden=entry;
  $('save').hidden=entry||ended;
  $('keys').hidden=entry||ended;
  if (entry) {
    map.inert=true;
    return;
  }
  const status=/\bHP:/.test(lines[23]);
  const text=lines.slice(0,status?22:24).map(s=>s.trim()).filter(Boolean);
  const all=text.join(' '), more=all.includes('--More--');
  const inMenu = /\(end\)|\(\d+ of \d+\)/.test(all) || text.length>3 || !tiles.length;
  terminal.hidden=!textView;
  panel.hidden=textView||!inMenu;
  if(!panel.hidden) menu(lines.slice(0,status?22:24).filter(s=>s.trim() && s.trim()!=='--More--' && s.trim()!=='(end)'));
  if(status) stats(lines[23],lines[22]);
  const msg=$('message');
  msg.textContent=inMenu ? '' : all.replace('--More--','').trim();
  msg.scrollTop=0;
  const prompts=$('prompt'); prompts.replaceChildren();
  const choices=all.match(/\[([ynq]+)\]/i);
  // A shortcut for Inventory is also an item letter. Northwest means Yes.
  // Keep literal typing available, but never turn movement into a menu decision.
  const itemPrompt=/\[.+\?\*?\]/.test(all);
  const direction=/\bdirection\?/i.test(all);
  const typing=/^#/.test(all);
  const choosing=!!(ended || more || choices || inMenu || itemPrompt || typing);
  map.inert=choosing;
  for (const b of $('pad').children) b.disabled=choosing;
  for (const b of document.querySelectorAll('#actions button, #save')) b.disabled=choosing || direction;
  if (ended) {
    $('where').textContent='Session ended';
    prompts.classList.add('ended');
    prompts.textContent=all.includes('Be seeing you') ? 'Saved. See the terminal to resume.' : 'You can close this tab.';
    for (const id of ['actions','pad','stats','view']) $(id).hidden=true;
    if (frame.chronicle) {
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([frame.chronicle], {type:'text/html'}));
      link.download='NyarlatHack.html';
      link.textContent='Download chronicle';
      prompts.replaceChildren(link);
    }
  } else {
    if (more) button(prompts,'Continue',' ').className='primary wide';
    else if (choices) {
      for (const key of choices[1]) button(prompts,({y:'Yes',n:'No',q:'Quit'})[key]||key,key);
    } else if (!inMenu && itemPrompt) button(prompts,'Show choices','?').className='primary wide';
    else if (inMenu) button(prompts,all.includes('(end)')?'Done':'Next page',' ').className='primary wide';
    else if (typing) button(prompts,'Enter','\r').className='primary wide';
    else {
      if (!direction) {
        if (all.endsWith('?')) button(prompts,'Space',' ');
        else button(prompts,'Look here',':');
      }
      if (!textView) {
        const zoom=button(prompts,overview?'Zoom in':'Overview');
        zoom.id='zoom';
        zoom.onclick=()=>{
          overview=!overview;
          zoom.textContent=overview?'Zoom in':'Overview';
          zoom.blur();
          draw();
        };
      }
    }
    button(prompts,'Esc','\x1b');
  }
  draw();
}

async function send(key='') {
  if (busy || frame?.ended) return;
  busy=true;
  clearTimeout(retry);
  try {
    const res=await fetch('/frame',{method:'POST', headers:{'X-Game':location.hash.slice(1),'X-Frame':String(frame?.serial)},body:key});
    if (!res.ok) throw new Error();
    frame=await res.json();
    $('error').hidden=true;
    render();
    if (!frame.ready && !frame.ended) retry=setTimeout(()=>send(),80);
  } catch {
    $('error').textContent='Connection lost. Open the full link printed by the running game to reconnect.';
    $('error').hidden=false;
  } finally {busy=false;}
}

function keyPanel(upper=false, ctrl=false) {
  const el=$('letters'); el.replaceChildren();
  for (let letters of ['1234567890','qwertyuiop','asdfghjkl','zxcvbnm','<>.,?*#-$=','!@+_:;/()','"'+String.fromCharCode(39)+'[]{}\\|~^%&'+String.fromCharCode(96)]) {
    const row=document.createElement('div');
    if(upper) letters=letters.toUpperCase();
    for (const c of letters) button(row,c,ctrl&&/[a-z]/i.test(c)?String.fromCharCode(c.toUpperCase().charCodeAt(0)-64):c);
    el.append(row);
  }
  const row=document.createElement('div'); el.append(row);
  const shift=button(row,'Shift'), control=button(row,'Ctrl');
  shift.setAttribute('aria-pressed',String(upper)); control.setAttribute('aria-pressed',String(ctrl));
  shift.onclick=()=>keyPanel(!upper,false); control.onclick=()=>keyPanel(false,!ctrl);
  button(row,'Back','\x08'); button(row,'Space',' '); button(row,'Enter','\r');
}

document.addEventListener('click',e=>{
  const b=e.target.closest('button[data-key]');
  if(b && !b.disabled) {
    if (keyboard.open) keyboard.close();
    b.blur();
    send(b.dataset.key);
  }
});
document.addEventListener('keydown',e=>{
  if(keyboard.open || !frame || frame.ended || e.metaKey || e.altKey || e.key==='Tab') return;
  if (e.target.closest('button') && ['Enter',' '].includes(e.key)) return;
  let key=({ArrowUp:'k',ArrowDown:'j',ArrowLeft:'h',ArrowRight:'l',Escape:'\x1b',Enter:'\r',Backspace:'\x08',Home:'y',PageUp:'u',End:'b',PageDown:'n'})[e.key] ?? e.key;
  if(e.code.startsWith('Numpad') && /^[1-9]$/.test(e.key)) key=arrows[(2-Math.floor((e.key-1)/3))*3+(e.key-1)%3];
  if (map.inert && arrows.includes(key) && key!==e.key) {
    e.preventDefault();
    return;
  }
  if(key.length!==1 || key.charCodeAt(0)>127) return;
  if (e.ctrlKey) {
    key=String.fromCharCode(key.toUpperCase().charCodeAt(0)&31);
    if (['\x00','\x03','\x1a'].includes(key)) return;
  }
  e.preventDefault();
  if(!e.repeat || arrows.includes(key)) send(key);
});
map.onclick=e=>{
  if(!center || !anchor || map.inert || !panel.hidden || !terminal.hidden) return;
  const dx=Math.floor((e.offsetX-anchor[0])/unit)-center[0], dy=Math.floor((e.offsetY-anchor[1])/unit)-center[1];
  const sx=Math.abs(dx)*2<Math.abs(dy)?0:Math.sign(dx), sy=Math.abs(dy)*2<Math.abs(dx)?0:Math.sign(dy);
  send(arrows[4+3*sy+sx]);
};
$('view').onclick=()=>{
  textView=!textView; $('view').textContent=textView?'Tiles':'Text'; $('view').blur(); render();
};
$('keys').onclick=()=>{keyPanel(); keyboard.showModal();};
$('dismiss').onclick=()=>keyboard.close();
keyboard.onclose=()=>$('keys').blur();
keyboard.onclick=e=>{if(e.target===keyboard) keyboard.close();};
for(const [key,label] of Object.entries({i:'Inventory',a:'Apply',',':'Pick up',s:'Search',o:'Open','>':'Down',e:'Eat','<':'Up'})) button($('actions'),label,key,true);
arrows.forEach((key,i)=>{
  const b=button($('pad'),'',key);
  const icon=document.createElement('span');
  if(i!==4) icon.style.transform='rotate('+[-45,0,45,-90,0,90,-135,180,135][i]+'deg)';
  b.append(icon);
  b.setAttribute('aria-label',['Northwest','North','Northeast','West','Wait','East','Southwest','South','Southeast'][i]);
});
// A resumed game at the same address has a new session fragment.
window.addEventListener('hashchange',()=>location.reload());
new ResizeObserver(draw).observe(map);
try {
  [ids]=await Promise.all([fetch('/tiles.json').then(r=>r.json()),atlas.decode()]);
  entrance();
  await send();
} catch {
  $('error').hidden=false;
  $('error').textContent='Could not load the game tiles. Reload the link from your terminal.';
}
