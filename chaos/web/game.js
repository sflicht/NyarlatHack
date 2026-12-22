import {bindMap,destination} from './map.js';
import {start,step,finish} from './transport.js';
import {COMMAND,DIRECTION,TARGET,EXTENDED,LINE,QUESTION,PAGE,PICK,MULTI,MORE,
        escape,catalogue,search,shortcut,actionLabel,loadActions,assign,suggestions,
        itemList,skillRow,inventoryLine,perception,perform,characterPrompt,chooseCharacter,
        readChoices,selectChoice} from './controls.js';
// The game owns every choice. Distortions affect only the displayed text and tiles.
const $ = id => document.getElementById(id);
const map = $('map'), terminal = $('terminal'), panel = $('panel'), keyboard = $('keyboard');
const atlas = new Image();
let ids, frame, busy = true, overview = false, textView = false;
let pan, scale, center, unit, anchor, reflection, previous, position;
const distortions=$('distortions');
try { distortions.checked=localStorage.getItem('nyarlathack-clear')!=='yes'; } catch {}
distortions.onchange=()=>{
  try { localStorage.setItem('nyarlathack-clear',distortions.checked?'no':'yes'); } catch {}
  render();
};
const arrows = ['y','k','u','h','.','l','b','j','n'];
const color = ['#a1b3d0','#ef8172','#92d08a','#e4bb76','#8ba9fa','#dc98e8','#79d5d5','#faf1db'];

function button(parent, label, key, hotkey = false) {
  const b = document.createElement('button');
  b.textContent = label;
  if (key) b.dataset.key = key;
  if (hotkey) {
    const k = document.createElement('kbd');
    k.textContent = key===' ' ? 'Space' : key;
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
  if (!frame || frame.ended || !map.clientWidth) return;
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
  const inset = $('bands').offsetHeight;
  const height = h - $('message').offsetHeight - inset;
  const mid = inset + height / 2;
  const ctx = map.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  const glow = ctx.createRadialGradient(w/2,mid,0,w/2,mid,Math.max(w,h)*0.64);
  glow.addColorStop(0,'#243443'); glow.addColorStop(0.6,'#111b26'); glow.addColorStop(1,'#0a1019');
  ctx.fillStyle = glow; ctx.fillRect(0,0,w,h);
  const visible = tiles.filter(t=>t[3]!==' ');
  if (!visible.length) {anchor=null;return;}
  const onCursor = visible.find(t=>t[0]===cursor[0] && t[1]===cursor[1]);
  // A travel interruption can move the hero before the next command.
  // Never move the highlight onto an ambiguous lookalike.
  const heroes=visible.filter(t=>t[3]==='@' && t[4]!==4);
  const hero=heroes.length===1 && (!center || center[3]==='@') && heroes[0];
  center = frame.input===TARGET ? cursor : (frame.input===COMMAND && onCursor) || hero || center || visible[0];
  const xs=visible.map(t=>t[0]), ys=visible.map(t=>t[1]);
  if (frame.input===TARGET) {xs.push(cursor[0]); ys.push(cursor[1]);}
  const left=Math.min(...xs), right=Math.max(...xs), top=Math.min(...ys), bottom=Math.max(...ys);
  const fit = Math.floor(Math.min((w-12)/(right-left+1), (height-12)/(bottom-top+1)));
  const preferred = w<550 || h<450 ? 32 : w>1100 ? 56 : 48;
  unit = overview ? Math.max(2,Math.min(32,fit)) : scale ?? preferred;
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
  if (pan) {
    // Keep at least one edge of the explored area within reach.
    anchor[0]=Math.round(Math.max(unit/2-(right+1)*unit,Math.min(w-unit/2-left*unit,pan[0])));
    anchor[1]=Math.round(Math.max(inset+unit/2-(bottom+1)*unit,Math.min(inset+height-unit/2-top*unit,pan[1])));
  }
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
    if ((active && frame.input===COMMAND) || bg===4) {
      ctx.fillStyle=bg===4?'#245777':'#8c6744'; ctx.fillRect(a+1,b+1,u-2,u-2);
    }
    if (active && reflection?.afterimage && !overview && g==='@' && id!==undefined) {
      ctx.save();
      ctx.globalAlpha=0.32;
      sprite(ctx,id,a+Math.round(u/10),b,u);
      ctx.restore();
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
    if (frame.echo?.[1]===y && frame.echo[0]===x && y>0) {
      ctx.strokeStyle='#f5a1c4'; ctx.lineWidth=u>16?3:1;
      ctx.strokeRect(a+1,b+1,u-2,u-2);
    }
    // The Understudy wears the hero's own tile. Only the game says which is which.
    if (frame.double && y>0 && frame.double[9]===y && frame.double[8]===x) {
      ctx.strokeStyle=frame.double[7]===3?'#ff6d5e':'#c9b6ff'; ctx.lineWidth=u>16?3:1;
      ctx.strokeRect(a+1,b+1,u-2,u-2);
    }
    // The reflection is paint on the floor. It has no hitbox or target.
    if (!overview && id===ids.floor && reflection?.shadow?.[0]===x && reflection.shadow[1]===y) {
      ctx.save();
      ctx.translate(a+u,b);
      ctx.scale(-1,1);
      ctx.globalAlpha=0.36;
      const double=onCursor?.[3]==='@' ? ids['t'+onCursor[2]] : ids.hero;
      sprite(ctx,double ?? ids.hero,0,0,u);
      ctx.restore();
    }
    if (active) {
      ctx.strokeStyle='#ffe4a0'; ctx.lineWidth=u>16?2:1;
      ctx.strokeRect(a+1,b+1,u-2,u-2);
    }
  }
  if (frame.input===TARGET) {
    ctx.strokeStyle='#fff2b6';
    ctx.lineWidth=3;
    ctx.strokeRect(anchor[0]+cursor[0]*u+1,anchor[1]+cursor[1]*u+1,u-2,u-2);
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

const actions=$('actions'), prompts=$('prompt'), pad=$('pad'), answer=$('answer');
const palette=$('commands'), filter=$('search'), results=$('results');
let book, tab, priorMessage, lastCommand;
let prefs,storageKey,draft,slot;
function readActions() {
  storageKey='nyarlathack-actions:'+ (frame.slot || 'local');
  let data;
  try { data=JSON.parse(localStorage.getItem(storageKey)); } catch {}
  prefs=loadActions(book,data);
}
function saveActions() {
  try {
    localStorage.setItem(storageKey,JSON.stringify({
      quick:prefs.quick.map(shortcut),recent:prefs.recent.map(shortcut)
    }));
  } catch {} // Private browsing can still keep this session's choices.
}
function drawActions() {
  actions.replaceChildren();
  for (const row of prefs.quick) {
    const b=button(actions,actionLabel(row));
    const key=shortcut(row);
    b.title=row.description+' ('+key+')';
    if (key.length===1) {
      const k=document.createElement('kbd');
      k.textContent=key;
      b.append(k);
    }
    b.onclick=()=>send(row,true);
  }
}
function choose(row) {
  if (!draft) {palette.close();send(row,true);return;}
  assign(draft,slot,row);
  slot=(slot+1)%draft.length;
  filter.value='';
  filter.blur();
  drawSlots();
  showResults();
}
function drawSlots() {
  const slots=$('slots');
  slots.replaceChildren();
  draft.forEach((row,i)=>{
    const b=button(slots,actionLabel(row));
    b.setAttribute('aria-pressed',String(i===slot));
    b.onclick=()=>{slot=i;drawSlots();};
  });
}

const heelHint="Hound’s Heel marks your Sanity. It won’t summon your pet.";
function drawSkill({name,rank,max,detail,key}) {
  const row=key ? button(panel,'',key) : document.createElement('div');
  row.className=key ? 'skill advance' : 'skill';
  const title=document.createElement('span');
  title.textContent=name;
  const level=document.createElement('span');
  level.textContent=rank;
  const progress=document.createElement('small');
  progress.textContent=detail;
  const cap=document.createElement('small');
  cap.textContent=detail==='Max rank' ? '' : 'Max '+max;
  row.append(title,level,progress,cap);
  if (key) {
    const action=document.createElement('strong');
    const shortcut=document.createElement('kbd');
    shortcut.textContent=key;
    action.append('Advance ',shortcut);
    row.append(action);
  } else panel.append(row);
}

function menu(lines,input) {
  const scroll=panel.scrollTop;
  const page=lines.find(s=>/\(\d+ of \d+\)/.test(s))||'';
  const keep=input===MULTI && panel.dataset.page===page && panel.dataset.title===lines[0];
  panel.dataset.page=page;
  panel.dataset.title=lines[0];
  panel.replaceChildren();
  for (const line of lines) {
    if (line==='(end)' || line==='--More--') continue;
    const skill=skillRow(line,input);
    if (skill) {drawSkill(skill);continue;}
    const item=line.match(/^(\S)\s+([-+#])\s+(.+)/);
    if (item && (input===PICK || input===MULTI)) {
      const b=button(panel,'',item[1]);
      const k=document.createElement('kbd');
      k.textContent=item[1];
      b.append(k);
      const id=ids['t'+frame.items?.[item[1]]];
      if (id!==undefined) {
        const icon=document.createElement('canvas');
        icon.width=icon.height=16;
        icon.setAttribute('aria-hidden','true');
        sprite(icon.getContext('2d'),id,0,0,16);
        b.append(icon);
      }
      b.append((item[2]==='-'?'':'✓ ')+item[3].replace(/\s+/g,' '));
      if (input===MULTI) b.setAttribute('aria-pressed',String(item[2]!=='-'));
    } else {
      const div=document.createElement('div');
      div.textContent=line.replace('--More--','');
      const heading=line.match(/^(Current skills|Pick a skill to advance): +\((\d+ slots?) available\)$/);
      if (heading) {
        div.className='heading';
        div.textContent=(input===PAGE?'No skills ready':'Choose a skill')+' · '+heading[2]+' free';
        const hint=document.createElement('small');
        hint.textContent=lines.some(s=>skillRow(s,input)?.detail)
          ? 'Practice by using a skill. Earn slots by leveling up.'
          : 'Save and reopen your game to see practice counts.';
        div.append(hint);
      } else if (line.endsWith(' Skills')) {
        div.className='heading';
      } else if (!item && (input===PICK || input===MULTI)) div.className='heading';
      panel.append(div);
    }
  }
  if (lines.some(line=>line.includes("Hound's Heel"))) {
    const note=document.createElement('small');
    note.textContent=heelHint;
    panel.append(note);
  }
  panel.scrollTop=keep?scroll:0;
  const ready=panel.querySelector('.advance');
  if (ready && ready.offsetTop+ready.offsetHeight>panel.clientHeight)
    panel.scrollTop=ready.offsetTop-panel.clientHeight/3;
}

function showResults() {
  const query=filter.value.trim();
  const picks=$('suggestions');
  picks.hidden=!!draft || !!query || tab!=='Common';
  picks.replaceChildren();
  const likely=picks.hidden ? [] : suggestions(book,prefs,frame,ids);
  for (const row of likely) {
    const b=button(picks,actionLabel(row));
    b.title=row.description;
    b.onclick=()=>choose(row);
  }
  const list=query ? search(book.commands,query) : book.tabs[tab].filter(row=>!likely.includes(row));
  $('tabs').hidden=!!query;
  for (const b of $('tabs').children) b.setAttribute('aria-pressed',String(b.textContent===tab));
  results.replaceChildren();
  for (const row of list) {
    const b=button(results,'');
    const key=document.createElement('kbd');
    key.textContent=shortcut(row);
    const name=document.createElement('strong');
    const title=({untrap:'Disarm a trap',cast:'Cast a spell',zap:'Zap a wand',rest:'Wait one turn',wait:'Tell pets to wait',glance:'Inspect a tile',
      look:'Look underfoot',travel:'Travel to a tile',pets:'Pet orders',enhance:'Improve skills',chat:'Talk',
      dropit:'Tell pets to drop items',seeall:'Show equipped items',getem:'Let pets attack peaceful creatures',
      previous:'Message history',help:'Game help',attributes:'Show attributes',versionext:'Show build options',
      quit:'Quit without saving'})[row.name]||row.description;
    name.textContent=title[0].toUpperCase()+title.slice(1);
    b.append(name,key);
    b.onclick=()=>choose(row);
  }
  if (!list.length) results.textContent='No matching commands.';
  results.scrollTop=0;
}

function showCommands(typing=false,edit=false) {
  if (busy || frame.input!==COMMAND) return;
  cancelGesture();
  draft=edit ? [...prefs.quick] : null;
  slot=0;
  $('commandTitle').textContent=edit?'Quick actions':'Commands';
  $('close').textContent=edit?'Done':'Close';
  $('editor').hidden=$('reset').hidden=!edit;
  if (edit) drawSlots();
  tab='Common';
  filter.value='';
  $('repeat').hidden=true;
  $('count').hidden=edit || !!frame.arg;
  filter.hidden=results.hidden=false;
  showResults();
  palette.showModal();
  if (typing) filter.focus();
  else $('close').focus();
}
$('count').onclick=()=>{
  $('suggestions').hidden=$('count').hidden=$('tabs').hidden=results.hidden=filter.hidden=true;
  $('repeat').hidden=false;
  $('amount').focus();
  $('amount').select();
};
$('repeat').onsubmit=e=>{
  e.preventDefault();
  palette.close();
  send({count:Number($('amount').value)});
};
$('reset').onclick=()=>{draft=loadActions(book).quick;slot=0;drawSlots();};
$('close').onclick=()=>{
  if (draft) {
    prefs.quick=draft;
    saveActions();
    drawActions();
  }
  palette.close();
};
palette.onclose=()=>document.activeElement?.blur();
filter.oninput=showResults;
palette.onkeydown=e=>{
  if (e.isComposing || !$('repeat').hidden) return;
  if (e.key.length===1 && e.key!==' ' && e.target!==filter && !e.altKey && !e.ctrlKey && !e.metaKey) filter.focus();
  const row=e.target.closest('#results button');
  if (e.key==='ArrowDown' || e.key==='ArrowUp') {
    e.preventDefault();
    if (e.key==='ArrowDown') (row?row.nextElementSibling:results.firstElementChild)?.focus();
    else (row?.previousElementSibling||filter).focus();
  } else if (e.target===filter && e.key==='Enter') {
    e.preventDefault();
    if (filter.value.trim()) results.querySelector('button')?.click();
  }
};
answer.onsubmit=e=>{
  e.preventDefault();
  const field=answer.querySelector('input');
  if (/[^\x20-\x7e]/.test(field.value)) {
    field.setCustomValidity('Use English letters, numbers, spaces or plain punctuation.');
    field.reportValidity();
    field.oninput=()=>field.setCustomValidity('');
  } else send({text:field.value});
};

function choices(message) {
  const options=Array.from(message.matchAll(/\[([^\]]+)\]/g)).at(-1)?.[1] || '';
  if (options==='*') button(prompts,'All items','*').className='primary';
  else if (options.includes('?')) {
    button(prompts,'Choose item','?').className='primary';
    if (options.includes('*')) button(prompts,'All items','*');
    if (options.startsWith('-')) button(prompts,'None','-');
  } else if (options && !/\s/.test(options) && options.length<16) {
    const names=/^[ynqa#]+$/i.test(options)?{y:'Yes',n:'No',q:'Quit',a:'All','#':'Number'}:{};
    for (const key of options) button(prompts,names[key]||key,key);
  } else {
    button(prompts,'Answer').onclick=()=>$('keys').click();
  }
}

let journal;
const onAstral=()=>frame.lines[23].startsWith('Astral Plane ');
const historyDialog=$('history');
$('memories').onclick=()=>{
  // These are memories of observations, never a scan of hidden monsters.
  const [x,y]=frame.cursor;
  const pets=frame.tiles.filter(t=>t[4]===4);
  const nearby=pets.filter(t=>Math.max(Math.abs(t[0]-x),Math.abs(t[1]-y))===1);
  const status=[];
  const sanity=frame.echo?.[3] ?? frame.market?.sanity;
  if (sanity!=null) status.push('Sanity '+sanity+' / 100');
  if (pets.length) status.push(nearby.length+' of '+pets.length+' visible pets beside you');
  $('condition').textContent=status.join('  ·  ');
  const entries=$('entries');
  entries.replaceChildren();
  function entry(when,what) {
    const line=document.createElement('li');
    const label=document.createElement('strong');
    label.textContent=when;
    line.append(label,what);
    entries.append(line);
  }
  $('vision').hidden=!frame.canDream;
  if (frame.canDream) {
    const cost=onAstral()?'Nyarlathotep offers a race to the altar.'
      :frame.market?'Try an answer, then choose for real.':'Try a path before you take it.';
    $('price').textContent=cost+' Wake on this turn even if you die. Spend your one dream now and you give up Dream again after death.';
  }
  if (frame.vision) {
    const v=frame.vision;
    entry('T'+v.turn,v.ascended?'Your double ascended on turn '+v.ascended+'. Can you beat it?'
      :'You spent your dream. You woke where you began.');
  }
  if (frame.echo?.[1] && frame.input===COMMAND) {
    entry('Now','Bargain while you can see the hound. It remembers one footprint per turn. Step out and back or stand on an Elder Sign for a free pact. The hunt ends after 60 turns or when you leave this level.');
    const ward=button(entries,'Draw a ward');
    ward.onclick=()=>{
      historyDialog.close();
      send(book.commands.find(c=>c.name==='ward'));
    };
  }
  if (!journal?.length && !frame.market && !frame.vision) entry('Now','Something is listening for footsteps. Try crossing your own trail.');
  for (const [turn,text] of [...(journal||[])].reverse()) entry('T'+turn,text);
  historyDialog.showModal();
  historyDialog.scrollTop=0;
};
$('foresee').onclick=()=>{
  if (!frame.canDream || busy) return;
  historyDialog.close();
  send({foresee:true});
};
$('closeHistory').onclick=()=>historyDialog.close();
historyDialog.onclose=()=>$('memories').blur();

const PARTS=[
  ['your hand',n=>'open '+(n===1?'a door':n+' doors')+' by hand'],
  ['your stride',n=>'turn back on your own path '+times(n)],
  ['your blow',n=>'kill '+times(n)+' up close, with the same weapon'],
  ['your patience',n=>'wait or search for '+n+' turns'],
  ['your voice',n=>'read, pray or zap '+times(n)],
  ['your way out',()=>'go back up'],
];
const times=n=>n===1?'once':n===2?'twice':n+' times';
const listed=names=>names.length<2?names.join(''):names.slice(0,-1).join(', ')+' and '+names[names.length-1];

// What the Understudy expects, knows and is about to do, src/chaos_understudy.c.
function understudy(waiting) {
  const band=$('double');
  if (!waiting && !frame.double) return;  // keep it while the game asks something
  band.replaceChildren();
  const [part,seen,need,left,habits,known,unforeseen,scene,,,level]=frame.double || [];
  const line=(tag,text,cls)=>{
    const item=document.createElement(tag);
    item.textContent=text;
    if (cls) item.className=cls;
    band.append(item);
    return item;
  };
  const has=PARTS.filter((_,i)=>known & (1<<i)).map(p=>p[0]);
  const holds=!has.length ? '' : 'It has '+listed(has)+(has.length<habits ? ': '+has.length+' of the '+habits+' it needs. ' : '. ');
  band.classList.toggle('near',scene>=2);
  if (scene===3) line('strong','It is here, with '+listed(has)+'.');
  else if (scene===4) line('strong','It is waiting for you to get well.');
  else if (scene===2) line('strong','It is coming, with '+listed(has)+'.');
  else if (part) {
    const says=line('strong','“You will '+PARTS[part-1][1](need)+'.”');
    if (need<=6 && need>1) {
      const pips=document.createElement('span');
      pips.className='pips';
      for (let i=0; i<need; i++) pips.append(Object.assign(document.createElement('i'),{className:i<seen?'on':''}));
      says.append(pips);
    } else if (seen) says.append(' '+seen+' so far.');
    line('span',left+(left===1?' step':' steps'),'steps');
    line('small',holds+'Prove it right and it learns '+PARTS[part-1][0]+'.');
  } else if (holds) line('small',holds+(has.length<habits ? '' : level ? 'It is waiting until you are worth being, at level '+level+'.' : 'That is enough. It is choosing its moment.'));
  if (unforeseen) line('span','Unforeseen ×'+unforeseen,'unforeseen').title='When you are close to death with an enemy beside you, time stops for four turns.';
  band.hidden=!band.childNodes.length;
}

function echoNotice(input,arg,turn) {
  understudy(input===COMMAND);
  const band=$('echo');
  band.replaceChildren();
  const [,y,fee,sanity,effects]=frame.echo || [];
  if (frame.journal) journal=frame.journal;
  // Only the standalone edition keeps a journal. The native banner says enough.
  const kept=frame.market?.trades!=null;
  $('memories').hidden=!journal && !kept && !frame.vision;
  $('memories').disabled=!kept && (input!==COMMAND || !!arg);
  const talk=input===COMMAND && !arg && y;
  const signs=['Whistles can confuse','Doors resist','Hunger quickens','Wards weaken']
    .filter((_,i)=>effects & (1<<i));
  if (frame.market) {
    const {name,sanity,reason,trades,collect,habit}=frame.market;
    const details=document.createElement('div');
    const title=document.createElement('strong');
    title.textContent='Night Market';
    details.append(title,' · The '+name+' · '+(habit ? collect?'Gives a habit back':'Paid in habits'
      : (collect?'4 to add to ':'4 of ')+sanity+' Sanity'));
    const hint=document.createElement('small');
    if (collect && trades) hint.textContent='You paid for '+trades+' bargains. Now you can buy back your voice.';
    else if (reason) hint.textContent='It came because '+reason+'.';
    const reply=frame.vision?.reply;
    if (!textView && distortions.checked && frame.vision?.turn===turn && reply?.stall===name)
      hint.textContent='In the dream, you said '+(reply.yes?'yes.':'no.');
    if (name==='cobbler') hint.textContent+=' Extends any timed speed you have.';
    if (hint.textContent) details.append(hint);
    band.append(details);
    if (frame.canDream) button(band,'Dream').onclick=$('memories').onclick;
  } else if (talk) {
    const details=document.createElement('div');
    const title=document.createElement('strong');
    title.textContent='Echo hound';
    const canPay=sanity>=52;
    details.append(title,!fee ? ' · Free' : canPay ? ' · 2 of '+sanity+' Sanity' : ' · Low Sanity');

    const hint=document.createElement('small');
    hint.textContent=fee ? 'One print per turn. Step out and back, or stand on an Elder Sign.' : 'It will follow you as a pet.';
    details.append(hint);
    band.append(details);
    if (fee && !canPay) button(band,'Ward').onclick=()=>send(book.commands.find(c=>c.name==='ward'));
    else button(band,fee?'Bargain':'Free pact').onclick=()=>send({bargain:true});
  } else if (input===COMMAND && frame.echo && !arg) {
    if (onAstral() && frame.canDream) {
      band.append('Nyarlathotep offers a race to the altar.');
      button(band,'Dream').onclick=$('memories').onclick;
    } else if (turn && frame.vision?.ascended && onAstral()) {
      const left=frame.vision.ascended-turn;
      band.textContent=left>0?'Your double ascends in '+left+(left===1?' turn.':' turns.'):'Your double reached the altar. You can still ascend.';
    } else if (signs.length) band.textContent=signs.join(' · ');
    else if (frame.lines[0].includes("Hound's Heel"))
      band.textContent=heelHint;
    else if (turn && turn===frame.vision?.turn) band.textContent='You wake. Your dream is spent.';
    else if (turn===1) band.textContent='Tap to step. Hold to travel. Drag or pinch the map.';
  }
  band.hidden=!band.childNodes.length;
}

function commandControls(arg) {
  const open=button(prompts,'# Commands');
  open.className='primary';
  open.onclick=()=>showCommands();
  if (arg) {
    button(prompts,'Cancel ×'+arg,escape);
    return;
  }
  const edit=button(prompts,'Edit');
  edit.title='Edit quick actions';
  edit.onclick=()=>showCommands(false,true);
  if (!textView) {
    const zoom=button(prompts,pan?'Center':overview?'Zoom':'Map');
    zoom.id='zoom';
    zoom.onclick=()=>{
      if (pan) pan=null;
      else overview=!overview;
      zoom.blur();
      render();
    };
  }
}

function responseControls(input,arg,all) {
  const page=all.match(/\((\d+) of (\d+)\)/);
  const morePages=page && Number(page[1])<Number(page[2]);
  const cancel=()=>button(prompts,'Cancel',escape);
  if (page && +page[1]>1) button(prompts,'Previous','<');
  if (morePages) button(prompts,'Next','>');
  switch(input) {
    case COMMAND: commandControls(arg); break;
    case DIRECTION:
      if (!arg) {
        button(actions,'Here','.');
        button(actions,'Up','<');
        button(actions,'Down','>');
      }
      cancel();
      break;
    case TARGET:
      button(actions,'Select','.').className='primary';
      button(actions,'Help','?');
      cancel();
      break;
    case QUESTION:
      if (frame.market) {
        button(prompts,frame.market.collect?'Sound the alarm':frame.market.habit?'Teach it':'Pay 4 Sanity','y');
        button(prompts,'Walk away','n');
      } else { choices(all); cancel(); }
      break;
    case MULTI:
      button(prompts,'All','.');
      button(prompts,'None','-');
      button(prompts,'Done','\r').className='primary';
      cancel();
      break;
    case PICK: cancel(); break;
    case PAGE:
      if (!morePages) button(prompts,all.includes('(end)')?'Done':'Continue',' ').className='primary';
      if (!all.includes('(end)')) button(prompts,'Skip',escape);
      break;
    case MORE:
      if (arg>32 && arg<127) button(prompts,'Choose '+String.fromCharCode(arg),String.fromCharCode(arg));
      button(prompts,'Continue ',' ',true).className='primary';
      button(prompts,'Esc',escape);
      break;
    case LINE: case EXTENDED:
      answer.hidden=false;
      answer.querySelector('input').value='';
      button(prompts,arg?'Clear':'Cancel',escape);
      break;
    default:
      button(prompts,'Space',' ');
      button(prompts,'Enter','\r');
      cancel();
  }
}

let creation,mode,hosted=false;

function welcome(inBrowser,slots=[]) {
  hosted=inBrowser;
  const saves=$('saves');
  if (slots.length) {
    saves.hidden=false;
    saves.textContent='Saved games';
    for (const slot of slots) {
      const resume=button(saves,(slot.interrupted?'Continue · ':'')+slot.label);
      resume.value='resume';
      resume.dataset.resume=slot.key;
      resume.formNoValidate=true;
    }
  }
  $('identity').hidden=!hosted;
  $('entry').prepend($('scene'));
  $('entry').hidden=$('newGame').hidden=false;
  $('loading').hidden=true;
  return new Promise(resolve=>{
    $('newGame').onsubmit=e=>{
      e.preventDefault();
      if (mode) return;
      mode=e.submitter?.value||'custom';
      $('newGame').hidden=$('entry').hidden=true;
      $('loading').hidden=false;
      $('loading').prepend($('scene'));
      resolve({name:$('heroName').value||'Rook',pet:$('pet').value,resume:e.submitter?.dataset.resume});
    };
  });
}

function buildMenu() {
  const {kind,description,items}=creation;
  const grid=$('choices'), other=$('alternatives');
  grid.replaceChildren();
  other.replaceChildren();
  $('origin').textContent=kind==='role'?'':description;
  $('stage').textContent=({role:'Choose a role',race:'Choose a race',gender:'Choose a gender',
    alignment:'Choose an alignment',inheritance:'Choose your inheritance',artifact:'Choose an heirloom'})[kind];
  $('scene').hidden=items.length>8;
  grid.classList.toggle('many',items.length>6);
  for (const {key,label} of items) {
    if (label==='Quit' && hosted) continue;
    if (label==='Random' || label==='Quit') {button(other,label,key,true);continue;}
    const text=kind==='inheritance' ? (key==='y'?'Inherit an artifact':'Start without an heirloom')
      : kind==='role'?label.replace(/^an? /,'').replace('/', ' / '):label[0].toUpperCase()+label.slice(1);
    const b=button(grid,text,key,true);
    if (kind==='inheritance') {
      if (key==='n') {b.className='primary';grid.prepend(b);}
      if (key==='y') {
        const hint=document.createElement('small');
        hint.textContent='Lower stats and tougher enemies';
        b.append(hint);
      }
    }
  }
  if (hosted) button(other,'Start over').onclick=()=>location.reload();
  $('entry').scrollTop=0;
  $('stage').focus({preventScroll:true});
}

// The original chronicle stays in the page while a new worker plays a
// temporary branch. Waking restores the same ending and download.
let ending;
async function enterDream(dream,note,wake) {
  if (busy) return;
  busy=true;
  ending={frame,wake};
  try {
    frame=await start(message=>{note.textContent=message;},async()=>({dream}));
    center=priorMessage=lastCommand=journal=previous=position=undefined;
    overview=textView=false;
    $('view').textContent='Text';
    busy=false;
    render();
  } catch {
    note.textContent='This dream could not be recovered. Your chronicle is still here.';
    ending=undefined;
    busy=false;
  }
}

function render() {
  cancelGesture();
  document.querySelector('nav').hidden=false;
  $('loading').hidden=true;
  if (frame.ended) {
    $('entry').hidden=$('play').hidden=document.querySelector('nav').hidden=true;
    $('where').textContent='';
    $('loading').hidden=false;
    if (ending) {
      ending.wake(frame.counterfeit);
      frame=ending.frame;
      ending=undefined;
    } else finish(frame,$('loading'),enterDream);
    return;
  }
  const {lines,tiles,cursor,input,arg}=frame;
  const full=lines.map(s=>Array.from(s.padEnd(80)));
  for (const [x,y,,g] of tiles) full[y][x]=g;
  const raw=full.map(r=>r.join('')).join('\n');
  const pos=cursor[1]*81+cursor[0];
  const mark=document.createElement('mark'); mark.textContent=raw[pos]||' ';
  terminal.replaceChildren(raw.slice(0,pos),mark,raw.slice(pos+1));
  const entry=!textView && !!creation;
  $('creation').hidden=!entry;
  $('entry').hidden=!entry;
  $('play').hidden=entry;
  $('save').hidden=entry;
  const asleep=frame.remaining!=null;
  $('save').disabled=!asleep && (input!==COMMAND || !!arg);
  $('save').textContent=asleep?'Wake · '+frame.remaining:'Save';
  $('save').title=asleep?(ending?'Wake and return to the chronicle':'Wake and return to your game'):'Save and leave';
  $('play').classList.toggle('dreaming',asleep);
  $('keys').hidden=entry;
  if (entry) {map.inert=true; buildMenu(); return;}
  $('scene').hidden=false;

  const turn=Number(lines[23].match(/\bT:(\d+)/)?.[1]);
  const level=lines[23].split(/\s+\$| HP:/)[0].trim();
  if (input===COMMAND && !arg && turn && position?.turn!==turn) {
    previous=position?.step;
    position={turn,step:[level,...cursor]};
  }
  echoNotice(input,arg,turn);
  const status=/\bHP:/.test(lines[23]);
  if (status) stats(lines[23],lines[22]);
  const text=lines.slice(0,status?22:24).map(s=>s.trim()).filter(Boolean);
  const all=text.join(' ');
  const inMenu=[PAGE,PICK,MULTI].includes(input) || (input===MORE && text.length>3);
  terminal.hidden=!textView;
  panel.hidden=textView||!inMenu;
  if (!panel.hidden) menu(distortions.checked ? text.map(line=>inventoryLine(frame,line)) : text,input);

  const msg=$('message');
  let message=all.replace('--More--','').replace('Press Ctrl^W or type #ward','Use #ward').trim();
  if (input===COMMAND && message===priorMessage) message='';
  if (input!==COMMAND) priorMessage=message;
  else if (message) priorMessage=undefined;
  if (input===COMMAND && arg) message='×'+arg+' · Choose an action or direction';
  if (input===DIRECTION && arg) message=({g:'Run',G:'Run to a fork',m:'Move',M:'Run',F:'Fight'})[String.fromCharCode(arg)]+' in which direction?';
  if (input===DIRECTION && !arg && lastCommand && /^In what direction/i.test(message)) message=lastCommand+' · Choose a direction';
  if (input===TARGET) message=(lastCommand==='Travel'?'Travel · ':lastCommand==='Glance'?'Inspect · ':'')+'Tap a tile or move the cursor and select.';
  reflection=!textView && distortions.checked ? perception(frame,level,turn,message,previous) : undefined;
  msg.classList.toggle('split',!!reflection?.split);
  msg.textContent=inMenu?'':reflection?.text ?? message;
  msg.scrollTop=0;

  prompts.replaceChildren();
  actions.replaceChildren();
  answer.hidden=true;
  answer.querySelector('input').setCustomValidity('');
  const aiming=[DIRECTION,TARGET].includes(input);
  pad.hidden=map.inert=!(aiming || input===COMMAND);
  pad.setAttribute('aria-label',aiming?'Choose a direction':'Move one step');
  pad.children[4].setAttribute('aria-label',input===TARGET?'Select tile':aiming?'Here':'Wait');
  pad.children[4].disabled=input===DIRECTION && !!arg;
  if (input===COMMAND) drawActions();
  responseControls(input,arg,all);
  actions.hidden=pad.hidden;
  $('play').classList.toggle('aim',aiming);
  map.setAttribute('aria-label',input===TARGET?'Select a tile':aiming?'Choose a direction':'Tap to step, hold to travel. Drag to pan or pinch to zoom.');
  if (!answer.hidden && matchMedia('(pointer:fine)').matches) answer.querySelector('input').focus({preventScroll:true});
  draw();
}

async function send(action,offerItems=false) {
  if (!frame || busy || frame.ended) return;
  if (action==='#' && frame.input===COMMAND) return showCommands(true);
  if (typeof action==='string' && '\x00\x03\x1a'.includes(action)) return;
  cancelGesture();
  pan=null;
  if (frame.input===COMMAND) {
    const row=action.destination ? book.commands.find(c=>c.name==='travel')
      : action.name ? action : book.commands.find(c=>c.key===action);
    const name=row?.name;
    if (row && frame.remaining==null && !['rest','save','quit','redraw','repeat'].includes(name)) {
      prefs.recent=[row,...prefs.recent].slice(0,24);
      saveActions();
    }
    lastCommand=name ? name[0].toUpperCase()+name.slice(1) : '';
  }
  busy=true;
  const main=document.querySelector('main');
  main.setAttribute('aria-busy','true');
  try {
    if (frame.remaining!=null && (action.wake || ((action==='S' || action.name==='save') && frame.input===COMMAND))) {
      frame=await step({wake:true});
    } else if (action.foresee && frame.canDream) {
      frame=await step({foresee:true});
    } else if (creation && !textView) {
      const choice=await selectChoice(creation,action,step);
      if (!choice) {busy=false;return;}
      frame=choice;
    } else frame=await perform(frame,action,step);
    if (frame.returnTo) {
      const resume=frame.returnTo;
      $('play').hidden=document.querySelector('nav').hidden=true;
      $('loading').hidden=false;
      const note=$('loading').querySelector('p');
      note.textContent='Waking…';
      center=priorMessage=lastCommand=journal=previous=position=undefined;
      frame=await start(message=>{note.textContent=message;},async()=>({resume}));
    }
    const picker=!frame.ended && offerItems && itemList(frame);
    if (picker) frame=await step(picker);
    creation=frame.ended ? null : await readChoices(frame,step,creation);
    busy=false;
    render();
  } catch (err) {
    failure(err.message);
  } finally {
    main.removeAttribute('aria-busy');
  }
}

function failure(message) {
  busy=true;
  $('loading').hidden=true;
  $('error').replaceChildren(message);
  $('error').hidden=false;
  const retry=button($('error'),'Reload');
  retry.onclick=()=>location.reload();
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
    if (b.dataset.key==='#' && frame?.input===COMMAND) showCommands();
    else if (b.id==='save' && frame.remaining!=null) send({wake:true});
    else send(b.dataset.key,actions.contains(b));
  }
});
document.addEventListener('keydown',e=>{
  if (!$('newGame').hidden) return;
  if (keyboard.open) return;
  if (e.target.closest('input') && !palette.open) {
    if (e.key==='Escape') { e.preventDefault(); send(escape); }
    return;
  }
  if(historyDialog.open || palette.open || e.isComposing || !frame || frame.ended || e.metaKey || e.altKey || e.key==='Tab') return;
  if (e.target.closest('button') && ['Enter',' '].includes(e.key)) return;
  let key=({ArrowUp:'k',ArrowDown:'j',ArrowLeft:'h',ArrowRight:'l',Escape:'\x1b',Enter:'\r',Backspace:'\x08',Home:'y',PageUp:'u',End:'b',PageDown:'n'})[e.key] ?? e.key;
  if(!map.inert && e.code.startsWith('Numpad') && /^[1-9]$/.test(e.key)) key=arrows[(2-Math.floor((e.key-1)/3))*3+(e.key-1)%3];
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
  if(!e.repeat || (frame.input===COMMAND && arrows.includes(key))) send(key);
});
const cancelGesture=bindMap(map,{
  view:()=>!busy && anchor && center && !map.inert && panel.hidden && terminal.hidden &&
    !palette.open && !keyboard.open && !historyDialog.open && {anchor,unit},
  move:(next,pinch)=>{
    if (overview && !pinch) return;
    overview=false;
    pan=next.anchor;
    scale=next.unit;
    if ($('zoom')) $('zoom').textContent='Center';
    draw();
  },
  canTravel:(x,y)=>frame.input===COMMAND && !frame.arg && destination(x,y) &&
    (x!==center[0] || y!==center[1]) && frame.tiles.some(([a,b,,g])=>a===x && b===y && g!==' '),
  mark:tile=>{
    const ring=$('travel');
    ring.hidden=!tile;
    if (!tile) return;
    ring.style.left=anchor[0]+tile[0]*unit+'px';
    ring.style.top=anchor[1]+tile[1]*unit+'px';
    ring.style.width=ring.style.height=unit+'px';
  },
  select:tap
});
window.addEventListener('pointerdown',e=>{if (e.target!==map) cancelGesture();},true);
window.addEventListener('blur',cancelGesture);
document.addEventListener('visibilitychange',cancelGesture);

function tap(x,y,travel) {
  const cell=destination(x,y);
  if (travel) return send({name:'travel',destination:cell});
  if (frame.input===TARGET) {
    if (cell) send(cell);
    return;
  }
  const dx=x-center[0], dy=y-center[1];
  if (!dx && !dy) {
    if (frame.input===COMMAND) send(':');
    else if (!frame.arg) send('.');
    return;
  }
  const sx=Math.abs(dx)*2<Math.abs(dy)?0:Math.sign(dx), sy=Math.abs(dy)*2<Math.abs(dx)?0:Math.sign(dy);
  send(arrows[4+3*sy+sx]);
};
$('view').onclick=()=>{
  textView=!textView; $('view').textContent=textView?'Tiles':'Text'; $('view').blur(); render();
};
$('keys').onclick=()=>{keyPanel(); keyboard.showModal();};
$('dismiss').onclick=()=>keyboard.close();
keyboard.onclose=()=>$('keys').blur();
for (const dialog of [keyboard,palette,historyDialog]) dialog.onclick=e=>{
  if (e.target!==dialog) return;
  const r=dialog.getBoundingClientRect();
  if (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom) dialog.close();
};
arrows.forEach((key,i)=>{
  const b=button($('pad'),'',key);
  const icon=document.createElement('span');
  if(i!==4) icon.style.transform='rotate('+[-45,0,45,-90,0,90,-135,180,135][i]+'deg)';
  b.append(icon);
  b.setAttribute('aria-label',['Northwest','North','Northeast','West','Wait','East','Southwest','South','Southeast'][i]);
});
new ResizeObserver(()=>{
  cancelGesture();
  if (pan && $('zoom')) $('zoom').textContent='Map';
  pan=null;
  draw();
}).observe(map);
try {
  // A restored background tab need not open saves or allocate a worker.
  while (document.hidden)
    await new Promise(resolve=>document.addEventListener('visibilitychange',resolve,{once:true}));
  atlas.src='/atlas.png';
  const [tiles,rows]=await Promise.all([fetch('/tiles.json').then(r=>r.json()),fetch('/commands.json').then(r=>r.json()),atlas.decode()]);
  ids=tiles;
  book=catalogue(rows);
  for (const title of Object.keys(book.tabs)) button($('tabs'),title).onclick=()=>{tab=title; showResults();};
  entrance();
  $('loading').prepend($('scene'));
  frame=await start(message=>{$('loading').querySelector('p').textContent=message;},welcome);
  if (characterPrompt(frame) && !mode) await welcome(false);
  readActions();
  frame=await chooseCharacter(frame,mode,step);
  creation=await readChoices(frame,step);
  $('entry').prepend($('scene'));
  busy=false;
  render();
} catch (err) {
  failure(err.message||'Could not load the dungeon. Check your connection and reload.');
}
