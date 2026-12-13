// Input requests from include/chaos_tty_input.h. Messages can outlive prompts.
export const COMMAND=1, DIRECTION=2, TARGET=3, EXTENDED=4, LINE=5,
  QUESTION=6, PAGE=7, PICK=8, MULTI=9, MORE=10;
export const escape='\x1b';

// The terminal letter is the only authority to advance. Older recoveries
// retain their original rank-only rows until the next deliberate save.
export function skillRow(line,input) {
  if (input!==PICK && input!==PAGE) return null;
  const match=line.trim().match(/^(?:(\S) +- +)?(.+?) +\[(Unskilled|Basic|Skilled|Expert|Master|Grand Master) \/ ([\w ]+)\](?: (.+))?$/);
  if (!match) return null;
  const [,letter,name,rank,max,progress='']=match;
  return {name,rank,max,key:input===PICK ? letter : undefined,
    detail:progress.replace(/^(\d+\/\d+) /,'$1 practice · ')};
}

const groups={
  Common:'untrap down up loot chat kick pray glance travel enhance pets look rest previous help',
  Explore:'glance look search untrap seetrap open close kick force loot travel jump swim sit ride teleport pickup up down overview annotate terrain',
  Items:'inventory apply pickup drop dropall eat quaff read wear takeoff puton remove wield swap dip rub invoke tip pay name adjust inventoryall takeoffall seeall',
  Skills:'enhance ability cast seespells zap fire throw quiver twoweapon style monster power ward engrave seal offer pray turn combo research',
  Pets:'pets chat come wait attack passive equip dropit getem downboy ride mount'
};
const prefixes=[
  ['g','Run until something interesting'],['G','Run past minor distractions'],
  ['m','Move without picking up or attacking'],['M','Run without picking up or attacking'],
  ['F','Fight in a direction'],['\x01','Repeat last command']
];
export function catalogue(rows) {
  const commands=rows.filter(c=>!['#','?'].includes(c.name));
  for (const [key,description] of prefixes) commands.push({name:description.split(' ')[0].toLowerCase(),key,description});
  const tabs={};
  for (const [title,names] of Object.entries(groups))
    tabs[title]=names.split(' ').map(name=>commands.find(c=>c.name===name));
  tabs.Explore.push(...commands.slice(-prefixes.length));
  tabs.More=commands.filter(c=>!Object.values(tabs).some(list=>list.includes(c)));
  return {tabs,commands};
}

export function shortcut({name,key}) {
  if (!key || key.charCodeAt(0)>127) return '#'+name;
  if (key.charCodeAt(0)<32) return 'Ctrl+'+String.fromCharCode(key.charCodeAt(0)+64);
  return key;
}

const defaults=['inventory','apply','pickup','search','open','eat'];
export function actionLabel(row) {
  if (row.key==='M') return 'Run past';
  const labels={pickup:'Pick up',dropall:'Drop all',puton:'Put on',takeoff:'Take off',
    takeoffall:'Remove all',glance:'Inspect',rest:'Wait',wait:'Pets wait',previous:'Messages',
    enhance:'Skills',seespells:'Spells',inventoryall:'List items',run:row.key==='G'?'Run to fork':'Run',
    updatestatus:'Status',discoveries:'Known',seeweapon:'Weapon',twoweapon:'Dual wield'};
  return labels[row.name] || row.name[0].toUpperCase()+row.name.slice(1);
}

export function loadActions(book,data) {
  const byId=id=>book.commands.find(c=>shortcut(c)===id);
  const quick=Array.isArray(data?.quick) ? data.quick.map(byId) : [];
  const recent=Array.isArray(data?.recent) ? data.recent.slice(0,24).map(byId).filter(Boolean) : [];
  return {quick:quick.length===defaults.length && quick.every(Boolean) && new Set(quick).size===quick.length
    ? quick : defaults.map(name=>book.commands.find(c=>c.name===name)),recent};
}

export function assign(quick,slot,row) {
  const prior=quick.indexOf(row);
  if (prior!==-1) quick[prior]=quick[slot];
  quick[slot]=row;
}

// Only the first page adapts. Use the last 24 choices, newest first.
// An adjacent closed door is a stronger cue than a single recent kick.
export function suggestions(book,{quick,recent},frame,ids) {
  const [cx,cy]=frame.cursor;
  const door=frame.tiles.some(([x,y,t])=>Math.max(Math.abs(cx-x),Math.abs(cy-y))===1 &&
    (ids['t'+t]===ids.door || ids['t'+t]===ids.door+1));
  const stairs=frame.lines[0].match(/(?:staircase|ladder) (up|down) here\b/i)?.[1].toLowerCase();
  const ready=/more confident in your .*skills|could be more dangerous/i.test(frame.lines[0]);
  const scores=new Map();
  recent.forEach((row,i)=>{
    const key=shortcut(row);
    scores.set(key,(scores.get(key)||0)+1-i/24);
  });
  const candidates=book.commands.filter(row=>!quick.includes(row) &&
    !['quit','save','repeat','rest','redraw'].includes(row.name));
  function score(row) {
    let value=scores.get(shortcut(row))||0;
    if (door && ['open','kick','untrap'].includes(row.name)) value+=2;
    if (ready && row.name==='enhance') value+=5;
    if (row.name===stairs) value+=4;
    if (row.name==='eat' && /Hungry|Weak|Fainting/.test(frame.lines[23])) value+=3;
    return value;
  }
  const first=['kick','loot','chat','untrap','zap','cast','travel','read','drop'];
  return candidates.filter(c=>first.includes(c.name)||score(c)>0)
    .sort((a,b)=>score(b)-score(a)||first.indexOf(a.name)-first.indexOf(b.name)).slice(0,3);
}

export function search(commands,query) {
  const q=query.trim().toLowerCase().replace(/^#/,'');
  const aliases={untrap:'disarm unlock trap',chat:'talk speak',glance:'inspect examine look',rest:'wait pass turn',kick:'door',apply:'use',loot:'chest container',travel:'go walk',enhance:'improve skills',quaff:'drink'};
  const rank=c=>c.name===q?0:c.name.startsWith(q)?1:c.name.includes(q)?2:3;
  return commands.filter(c=>(c.name+' '+c.description+' '+(aliases[c.name]||'')).toLowerCase().includes(q))
    .sort((a,b)=>rank(a)-rank(b));
}

// Open the native item picker only when a tapped action offers one.
// Leave special choices (e.g. bare hands) and keyboard prompts intact.
export function itemList(frame) {
  if (frame.ended || frame.input!==QUESTION) return;
  const query=frame.lines.slice(0,3).join(' ').replace(/\s+/g,' ').trim();
  if (/What do you want to .+\? \[[a-zA-Z][a-zA-Z-]* or \?\*\]/.test(query)) return '?';
  if (/What do you want to .+\? \[\*\]/.test(query)) return '*';
}

// A command is one intent. Never queue answers to follow-up questions.
// The tty may autocomplete a suffix. Its argument counts actual input only.
export async function perform(frame,action,step) {
  if (frame.ended) return frame;
  if (typeof action==='string') return step(action);
  if (typeof action==='number') return frame.input===TARGET ? step(action) : frame;
  if (action.destination!==undefined) {
    if (frame.input!==COMMAND || frame.arg) return frame;
    frame=await step('_');
    return !frame.ended && frame.input===TARGET ? step(action.destination) : frame;
  }
  if (action.bargain) {
    // Only address a visible hound, and never answer the price question.
    if (frame.input!==COMMAND || frame.arg || !frame.echo?.[1]) return frame;
    frame=await perform(frame,{name:'chat'},step);
    if (frame.ended || frame.input!==DIRECTION || frame.arg) return frame;
    return step('.');
  }
  if (action.count) {
    if (frame.input!==COMMAND || frame.arg || !Number.isInteger(action.count) || action.count<1 || action.count>200) return frame;
    let count=0;
    for (const digit of String(action.count)) {
      frame=await step(digit);
      count=count*10+Number(digit);
      if (frame.ended || frame.input!==COMMAND || frame.arg!==count) return frame;
    }
    return frame;
  }
  let {text}=action;
  if (action.name) {
    if (frame.input!==COMMAND) return frame;
    // Native single keys also avoid collisions such as #drop completing to #dropit.
    if (action.key && action.key.charCodeAt(0)<128) return step(action.key);
    frame=await step('#');
    if (frame.input!==EXTENDED || frame.arg!==0) return frame;
    text=action.name;
  }
  const {input,arg}=frame;
  if (![LINE,EXTENDED].includes(input) || typeof text!=='string' || /[^\x20-\x7e]/.test(text)) return frame;
  for (let i=0;i<=text.length;i++) {
    if (frame.ended || frame.input!==input || frame.arg!==arg+i) return frame;
    frame=await step(text[i]??'\r');
  }
  // A skill can be ready even if the first page has no selectable rows.
  // Page forward only within that menu. Never send a skill's letter.
  if (input===EXTENDED && frame.input===PICK &&
      frame.lines?.some(s=>s.trimStart().startsWith('Pick a skill to advance:'))) {
    for (let page=1; !frame.ended && frame.input===PICK; page++) {
      const match=pageOf(frame);
      if (!match || +match[1]!==page || page>=+match[2] ||
          frame.lines.some(s=>/^\s*\S\s+-\s+/.test(s))) break;
      frame=await step('>');
    }
  }
  return frame;
}

// Let the engine enumerate legal combinations. It skips menus with one choice.
export function characterPrompt(frame) {
  return !frame.ended && !frame.input && frame.lines.some(s=>s.includes("Shall I pick a character"));
}

function options(frame,page) {
  return frame.lines.flatMap(line=>{
    const m=line.trim().match(/^(\S)\s+-\s+(.+)/);
    return m ? [{key:m[1],label:m[2],page}] : [];
  });
}

export function characterMenu(frame) {
  if (frame.ended || frame.input!==PICK) return null;
  const heading=frame.lines.find(line=>/Pick a role for|Pick the (race|gender|alignment|inheritance) of|Which artifact did you inherit/.test(line));
  if (!heading) return null;
  const [,kind,description]=heading.match(/Pick (?:a|the) (\w+) (?:for|of) your (.+)/) || [null,'artifact',''];
  return {kind,description,items:options(frame,1)};
}

export async function chooseCharacter(frame,mode,step) {
  if (!characterPrompt(frame)) return frame;
  frame=await step(mode==='random'?'y':'n');
  if (mode==='quick') {
    for (const [kind,key] of Object.entries({role:'T',race:'h',gender:'m',alignment:'n'})) {
      const menu=characterMenu(frame);
      if (menu?.kind!==kind || !menu.items.some(item=>item.key===key)) break;
      frame=await step(key);
    }
  }
  return frame;
}

function pageOf(frame) {
  return frame.input===PICK && frame.lines.join(' ').match(/\((\d+) of (\d+)\)/);
}

// Only the current page's letters are live in tty menus. Read the other
// pages without selecting anything, then leave the first page active.
export async function readChoices(frame,step,previous) {
  // In text mode a player can turn pages. Only page one has a heading.
  const current=Number(pageOf(frame)?.[1]||1);
  if (current>1 && previous) return {...previous,page:current};
  const menu=characterMenu(frame);
  if (!menu) return null;
  const total=Number(pageOf(frame)?.[2]||1);
  for (let page=2;page<=total;page++) {
    const next=await step('>');
    if (Number(pageOf(next)?.[1])!==page) throw Error('Character menu changed. Reload to start again.');
    menu.items.push(...options(next,page));
  }
  for (let page=total-1;page>0;page--) {
    if (Number(pageOf(await step('<'))?.[1])!==page) throw Error('Could not return to the character menu.');
  }
  return menu;
}

export async function selectChoice(menu,key,step) {
  const item=menu.items.find(i=>i.key===key);
  if (!item) return;
  let page=menu.page||1;
  while (page!==item.page) {
    const forward=page<item.page;
    page+=forward?1:-1;
    const next=await step(forward?'>':'<');
    if (Number(pageOf(next)?.[1])!==page) return next;
    if (page===item.page && !options(next,page).some(i=>i.key===key && i.label===item.label)) return next;
  }
  return step(key);
}

// Only change the visible reading. The terminal, targets and keys stay intact.
export function inventoryLine(frame,line) {
  if (frame.remaining!=null) return line;
  if (frame.habit?.insist===line) return line+'  I said ours.';
  if (frame.habit?.item===line) return line.replace(/^([a-zA-Z] - )(a|an|the) /,'$1our ');
  return line;
}

export function perception(frame,level,turn,text,previous) {
  if (frame.remaining!=null) return {text};
  if (frame.input!==COMMAND || frame.arg || !turn) return {text};
  if (!text && frame.habit?.voice) return {text:frame.habit.voice,afterimage:true,split:true};
  const [, , ,sanity,effects]=frame.echo||[];
  const offset=turn-frame.vision?.turn;
  const future=frame.vision?.path?.[offset];
  const odds=sanity<15?14:sanity<35?37:effects?71:0;
  const hash=Math.imul(turn,2654435761)>>>0;
  const leak=odds && ((hash ^ (hash>>>16))>>>0)%odds===0;
  const heard=/^You (hear |see here |smell )/.test(text) && !/[?\n]/.test(text);
  if (!future && (!leak || (text && !heard))) return {text};
  const step=future || previous;
  let shadow;
  if (step && step[0]===level) {
    const [,x,y]=step;
    const [cx,cy]=frame.cursor;
    if ((cx!==x || cy!==y) && frame.tiles.some(([a,b,,g,bg])=>
        a===x && b===y && bg==null && (g==='·' || g==='.'))) shadow=[x,y];
  }
  if (!leak && !shadow) return {text};
  if (!text && shadow && offset===1 && future) text='You remember standing there.';
  // At low Sanity the narration slips into first person. When the Chaos
  // is present, or the other path crosses ours, someone speaks with us.
  const voice=effects || future ? 'We' : 'I';
  if (heard) text=voice+text.slice(3);
  return {shadow,text,split:heard,afterimage:!!leak && !shadow && !future};
}
