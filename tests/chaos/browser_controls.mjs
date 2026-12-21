// Run with node --test tests/chaos/browser_controls.mjs
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {
  COMMAND, DIRECTION, TARGET, EXTENDED, LINE, QUESTION, PAGE, PICK, MULTI, MORE,
  catalogue, escape, perform, search, shortcut, skillRow, itemList, perception
} from '../../chaos/web/controls.js';

const rows = JSON.parse(readFileSync(new URL('../../chaos/web/commands.json', import.meta.url)));
const {commands, tabs} = catalogue(rows);
const byName = name => commands.find(c => c.name === name);
const frame = (input, arg = 0) => ({input, arg});
const idle = frame(COMMAND);
const ended = {...idle, ended: true};

// Check every key at the input boundary that consumes it. An unexpected
// extra key would answer the next prompt or start a second command.
async function expectSteps(start, action, ...steps) {
  let index = 0;
  const result = await perform(start, action, async key => {
    assert.ok(index < steps.length, 'unexpected input ' + JSON.stringify(key));
    const [expected, next] = steps[index++];
    assert.equal(key, expected);
    return next;
  });
  assert.equal(index, steps.length);
  assert.equal(result, steps.length ? steps.at(-1)[1] : start);
}

test('every playable action is reachable in a tab and appears once in search', () => {
  const playable = rows.filter(c => c.name !== '#' && c.name !== '?');
  assert.equal(playable.length, 107);
  assert.equal(new Set(playable.map(c => c.name)).size, playable.length);
  assert.ok(playable.every(c => c.description && !c.name.startsWith('wiz')));
  const prefixKeys = ['g', 'G', 'm', 'M', 'F', '\x01'];
  const prefixes = commands.filter(c => prefixKeys.includes(c.key));
  assert.deepEqual(new Set(prefixes.map(c => c.key)), new Set(prefixKeys));
  assert.deepEqual(new Set(commands), new Set([...playable, ...prefixes]));
  assert.equal(commands.length, new Set(commands).size);
  assert.deepEqual(new Set(Object.values(tabs).flat()), new Set(commands));
  for (const [title, list] of Object.entries(tabs)) {
    assert.ok(list.length && list.every(Boolean), title);
    assert.equal(new Set(list).size, list.length, title);
  }
  assert.ok(tabs.Common.includes(byName('untrap')));
  assert.ok(tabs.Pets.includes(byName('wait')));
  assert.ok(tabs.Explore.includes(byName('travel')));
  assert.ok(tabs.Items.includes(byName('inventory')));
  assert.ok(tabs.Skills.includes(byName('enhance')));
  assert.ok(tabs.More.includes(byName('quit')));
});

test('search normalizes #names and prioritizes actions over partial matches and synonyms', () => {
  const find = q => search(commands, q).map(c => c.name);
  assert.equal(find('  #DrOp  ')[0], 'drop');
  assert.ok(find('drop').includes('dropit'));
  assert.equal(find('wait')[0], 'wait'); // pet order
  assert.ok(find('wait').includes('rest')); // hero action
  for (const q of ['improve', '#Improve', 'improve skills', 'skills', '#enhance'])
    assert.equal(find(q)[0], 'enhance');
  assert.ok(find('disarm').includes('untrap'));
  assert.ok(find('speak').includes('chat'));
  assert.ok(find('drink').includes('quaff'));
  assert.ok(find('staircase').includes('down'));
  assert.deepEqual(find('nosuchcommand'), []);
  assert.deepEqual(search(commands, ''), commands);
});

test('direct keys bypass # completion collisions and preserve case and Ctrl', async () => {
  for (const [name, key, label] of [
    ['drop', 'd'], ['down', '>'], ['version', 'v'], ['rest', '.'],
    ['save', 'S'], ['kick', '\x04', 'Ctrl+D'], ['overview', '\x0f', 'Ctrl+O']
  ]) {
    const action = byName(name);
    assert.equal(shortcut(action), label ?? key);
    await expectSteps(idle, action, [key, frame(QUESTION)]);
  }
  const rush = commands.find(c => c.key === 'g');
  await expectSteps(idle, rush, ['g', frame(DIRECTION, 103)]);
});

test('unbound and Meta commands use ASCII, even when the tty shows a completed suffix', async () => {
  for (const action of commands.filter(c => !c.key || c.key.charCodeAt(0) > 127)) {
    assert.equal(shortcut(action), '#' + action.name);
    const letters = [...action.name].map((key, i) =>
      [key, {...frame(EXTENDED, i + 1), lines: ['# ' + action.name]}]);
    await expectSteps(idle, action, ['#', frame(EXTENDED)], ...letters, ['\r', frame(PICK)]);
  }
  for (const name of ['ability', 'dash', 'unseeinvis', 'mount', 'loot', 'chat', 'wait']) {
    assert.equal(shortcut(byName(name)), '#' + name);
  }
});

test('find an eligible skill on a later page without spending a slot',async()=>{
  const name='enhance';
  const letters=[...name].map((ch,i)=>[ch,frame(EXTENDED,i+1)]);
  const first={...frame(PICK),lines:['Pick a skill to advance:  (5 slots available)','(1 of 2)']};
  const ready='  a -   wand damage    [Unskilled / Basic]';
  const second={...frame(PICK),lines:[ready,'(2 of 2)']};
  await expectSteps(idle,byName(name),['#',frame(EXTENDED)],...letters,['\r',first],['>',second]);
  first.lines.push(ready);
  await expectSteps(idle,byName(name),['#',frame(EXTENDED)],...letters,['\r',first]);
});

test('a changed request, wrong input length, or game end stops an extended command', async () => {
  const pets = byName('pets');
  for (const next of [frame(MORE), frame(PICK), frame(EXTENDED, 1), ended]) {
    await expectSteps(idle, pets, ['#', next]);
  }
  for (const next of [frame(LINE, 1), frame(QUESTION), frame(EXTENDED, 0),
    frame(EXTENDED, 4), {...frame(EXTENDED, 1), ended: true}]) {
    await expectSteps(idle, pets, ['#', frame(EXTENDED)], ['p', next]);
  }
  await expectSteps(idle, pets, ['#', frame(EXTENDED)], ['p', frame(EXTENDED, 1)],
    ['e', frame(EXTENDED, 2)], ['t', frame(EXTENDED, 3)], ['s', frame(QUESTION)]);
});

test('line entry appends to the current field and cannot inject control characters', async () => {
  await expectSteps(frame(LINE, 3), {text: ' A'}, [' ', frame(LINE, 4)],
    ['A', frame(LINE, 5)], ['\r', frame(QUESTION)]);
  await expectSteps(frame(EXTENDED, 2), {text: ''}, ['\r', frame(DIRECTION)]);
  for (const text of ['a\rS', 'a\nb', 'a\x1b', 'a\x7f', 'é']) {
    await expectSteps(frame(LINE), {text});
  }
  await expectSteps(idle, {text: 'quit'});
});

test('counts wait for the engine to echo each digit and leave the action to the player', async () => {
  await expectSteps(idle, {count: 1}, ['1', frame(COMMAND, 1)]);
  await expectSteps(idle, {count: 200}, ['2', frame(COMMAND, 2)],
    ['0', frame(COMMAND, 20)], ['0', frame(COMMAND, 200)]);
  for (const count of [-1, 0, 1.5, 201, '12']) await expectSteps(idle, {count});
  await expectSteps(frame(COMMAND, 3), {count: 12});
  for (const next of [frame(COMMAND, 2), frame(QUESTION, 1), {...frame(COMMAND, 1), ended: true}]) {
    await expectSteps(idle, {count: 12}, ['1', next]);
  }
  await expectSteps(frame(COMMAND, 12), byName('search'), ['s', frame(MORE)]);
});

test('only map targeting accepts a cell and only a command request accepts a new action', async () => {
  const cell = 256 + 5 * 80 + 12;
  await expectSteps(frame(TARGET), cell, [cell, idle]);
  for (const input of [0, COMMAND, DIRECTION, TARGET, EXTENDED, LINE, QUESTION, PAGE, PICK, MULTI, MORE]) {
    const start = frame(input);
    if (input !== TARGET) await expectSteps(start, cell);
    if (input !== COMMAND) {
      await expectSteps(start, byName('drop'));
      await expectSteps(start, byName('pets'));
      await expectSteps(start, {count: 3});
    }
  }
  await expectSteps(frame(DIRECTION), escape, [escape, idle]);
  await expectSteps(frame(QUESTION), 'n', ['n', idle]);
  for (const action of ['y', cell, byName('rest'), {count: 20}, {text: 'ok'}]) {
    await expectSteps(ended, action);
  }
});

test('only explicit item prompts open a list and special choices stay available', () => {
  const prompt = (message, input=QUESTION) => itemList({input,lines:message.split('\n')});
  assert.equal(prompt('What do you want to use or apply? [ag or ?*]'), '?');
  assert.equal(prompt('What do you want to drop?\n[a-g or ?*]'), '?');
  assert.equal(prompt('What do you want to wear? [*]'), '*');
  assert.equal(prompt('What do you want to wield? [- ab or ?*]'), undefined);
  assert.equal(prompt('What do you want to use or apply? [ag or ?*]', COMMAND), undefined);
  assert.equal(prompt('Really save? [yn] (n)'), undefined);
});

test('bargain targets only a visible echo hound and leaves the price unanswered', async () => {
  const hunt = {...idle, echo:[6,3,2,88,0]};
  const action = {bargain:true};
  const extended = ['#', frame(EXTENDED)];
  const name = [...'chat'].map((key,i)=>[key,frame(EXTENDED,i+1)]);
  await expectSteps(idle, action);
  await expectSteps({...hunt,arg:2}, action);
  await expectSteps({...hunt,echo:[0,0,0,88,2]}, action);
  await expectSteps(hunt, action, extended, ...name, ['\r',frame(DIRECTION)], ['.',frame(QUESTION)]);
  for (const stop of [frame(MORE), frame(COMMAND), frame(QUESTION), frame(DIRECTION,1), ended])
    await expectSteps(hunt, action, extended, ...name, ['\r',stop]);
});

test('an echo walks only on visible empty ground, at the right time and depth',()=>{
  const vision={turn:89,path:[null,['Dlvl:4',5,8]]};
  const base={input:1,arg:0,cursor:[4,8],echo:[0,0,0,98,0],vision,
    tiles:[[4,8,11,'@',null,null],[5,8,2055,'·',null,null]]};
  const message='You hear a jackal howling at the moon.';
  const original=structuredClone(base);
  const see=(f=base,level='Dlvl:4',turn=90)=>perception(f,level,turn,message);
  assert.deepEqual(see().shadow,[5,8]);
  assert.equal(see().text,'We hear a jackal howling at the moon.');
  assert.deepEqual(base,original);
  for (const f of [{...base,input:3},{...base,arg:4},{...base,remaining:5},
                   {...base,cursor:[5,8]},{...base,tiles:[]},
                   ...['d','@','>','^',' ',')','+'].map(g=>({...base,tiles:[[5,8,12,g]]}))])
    assert(!see(f).shadow);
  assert(!see(base,'Dlvl:5').shadow);
  assert(!see(base,'Dlvl:4',92).shadow);
  for(const line of ['Pay 4 Sanity?', 'You hit the orc!', 'You feel dizzy.  Really attack?'])
    assert.equal(perception(base,'Dlvl:4',90,line).text,line);
});

test('low Sanity intrusions are deterministic, rare, and leave prompts alone',()=>{
  for (const sanity of [0,12,24,34,35,99]) {
    const f={input:1,cursor:[8,8],tiles:[[7,8,2055,'·']],echo:[0,0,0,sanity,0]};
    let count=0;
    for(let t=1;t<=1000;t++) {
      const sample=()=>perception(f,'Dlvl:1',t,'',['Dlvl:1',7,8]);
      assert.deepEqual(sample(),sample());
      if(sample().shadow) count++;
      for (const input of [2,3,4,5,6,7,8,9,10]) {
        const p=perception({...f,input},'Dlvl:1',t,'You hear a voice.',['Dlvl:1',7,8]);
        assert.equal(p.text,'You hear a voice.');
        assert(!p.shadow);
      }
    }
    if (sanity>=35) assert.equal(count,0);
    else assert(count>=10 && count<=120,count);
  }
});

test('only the narrator changes, with different voices for Sanity and Chaos',()=>{
  const messages=['You hear a bell.','You smell smoke.','You see here a key.'];
  for (const [sanity,effects,voice] of [[9,0,'I'],[9,1,'We'],[80,8,'We'],[80,0,null]]) {
    const f={input:COMMAND,cursor:[8,8],tiles:[[7,8,2055,'·']],echo:[0,0,0,sanity,effects]};
    let altered=0;
    for (let t=1;t<=2000;t++) {
      const read=text=>perception(f,'Dlvl:2',t,text,['Dlvl:2',7,8]);
      const silent=read('');
      assert.equal(silent.text,'');
      for(const line of ['You lose 2 HP.','You see here a ring.  Pick it up?','You are dying.']) {
        assert.equal(read(line).text,line);
        assert(!read(line).split);
        assert(!read(line).shadow);
        assert(!read(line).afterimage);
      }
      for(const line of messages) {
        const p=read(line);
        assert.equal(p.text,silent.shadow?voice+line.slice(3):line);
        assert.equal(!!p.split,!!silent.shadow);
      }
      const still=perception(f,'Dlvl:2',t,'',['Dlvl:2',8,8]);
      assert.equal(!!still.afterimage,!!silent.shadow);
      assert(!still.shadow);
      if (silent.shadow) altered++;
    }
    if (voice) assert(10<altered && altered<200);
    else assert.equal(altered,0);
  }
});

test('only a native choice can spend a skill slot, even at full practice',()=>{
  const row='bare handed combat [Unskilled / Expert] ';
  assert.deepEqual(skillRow(row+'19/20 1 slot',PAGE),{
    name:'bare handed combat',rank:'Unskilled',max:'Expert',key:undefined,
    detail:'19/20 practice · 1 slot'
  });
  assert.equal(skillRow(row+'20/20 Need 1 slot',PICK).key,undefined);
  assert.equal(skillRow(row+'20/20 Need 1 slot',PICK).detail,'20/20 practice · Need 1 slot');
  assert.equal(skillRow('a - '+row+'21/20 1 slot',PICK).key,'a');
  assert.equal(skillRow('a - '+row+'21/20 1 slot',PAGE).key,undefined);
  assert.equal(skillRow('martial arts [Grand Master / Grand Master] Max rank',PAGE).detail,'Max rank');
  assert.equal(skillRow('a -   wand damage    [Unskilled / Basic]',PICK).key,'a');
  assert.equal(skillRow('b - a scroll [unpaid]',PICK),null);
});
