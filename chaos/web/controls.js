// Input requests from include/chaos_tty_input.h. Messages can outlive prompts.
export const COMMAND=1, DIRECTION=2, TARGET=3, EXTENDED=4, LINE=5,
  QUESTION=6, PAGE=7, PICK=8, MULTI=9, MORE=10;
export const escape='\x1b';

const groups={
  Common:'untrap loot chat kick pray glance travel enhance pets look rest previous help',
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

export function search(commands,query) {
  const q=query.trim().toLowerCase().replace(/^#/,'');
  const aliases={untrap:'disarm unlock trap',chat:'talk speak',glance:'inspect examine look',rest:'wait pass turn',kick:'door',apply:'use',loot:'chest container',travel:'go walk',enhance:'skills',quaff:'drink'};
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
  return frame;
}
