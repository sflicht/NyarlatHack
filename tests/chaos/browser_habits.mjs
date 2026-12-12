import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {runInNewContext} from 'node:vm';
import {COMMAND,LINE,MORE,PICK,QUESTION,inventoryLine,perception} from '../../chaos/web/controls.js';

const code=readFileSync(new URL('../../chaos/standalone/run.js',import.meta.url),'utf8');
const Habits=runInNewContext(code+'\nHabits');
function play(base) {
  const habits=new Habits(base);
  function see(key,input=COMMAND,top='',arg=0,body='',turn=42,status='') {
    const lines=Array(24).fill('');
    lines[0]=top;
    lines[1]=body;
    lines[23]='Dlvl:1 HP:12(12) T:'+turn+' '+status;
    const f={input,arg,lines,echo:see.echo};
    f.habit=habits.see(f,key,turn,see.awake);
    return f;
  }
  see.state=habits.state;
  see.echo=[0,0,0,98,0];
  see();
  return see;
}

test('two returns earn a single double take, even across a save and touch picker',()=>{
  const flute='a - an uncursed wooden flute (weapon in hand) {5}';
  const look=(send,item=flute)=>{
    send('\x1b');
    return inventoryLine(send('i',PICK,'Inventory: 177/500 weight',0,item),item);
  };
  const before=play();
  before.echo=[9,8,2,90,0];
  for(let n=0;n<2;n++) {
    before('w',QUESTION,'What do you want to wield?');
    before('a',MORE,flute+'.--More--');
    before(' ',COMMAND,flute+'.');
    assert.equal(look(before),flute);
    before('\x1b');
    before('x',COMMAND,'h - an uncursed tin whistle (weapon in hand) {3}.');
  }
  const base=structuredClone(before.state);
  for (let i=0;i<2;i++) {
    const send=play(before.state);
    send('w',QUESTION,'What do you want to wield?');
    send('?',PICK,'What do you want to wield?');
    send('a',COMMAND,flute+'.');
    const other=flute.replace('flute','harp');
    assert.equal(look(send,other),other);
    assert.equal(look(send),flute.replace('an ','our '));
    assert.equal(send(' ',PICK,'(2 of 2)',0,flute).habit,undefined);
    assert.equal(look(send),flute);
    assert.equal(look(send),flute+'  I said ours.');
    assert.equal(look(send),flute);
    assert.deepEqual(structuredClone(before.state),base);
  }
});

test('only quiet searches teach the count, and each voice speaks once',()=>{
  for(const next of [0,19]) {
    const send=play();
    function search(n,text='') {
      if(n) send(String(n),COMMAND,'',n);
      return send('s',COMMAND,text);
    }
    for(let i=0;i<3;i++) {
      send('0'); assert(!search(7).habit);
      send('7',LINE,'Name?',7); assert(!send('s').habit);
      assert(!search(7,'You stop searching.').habit);
    }
    assert.equal(send.state.times,undefined);
    for(let i=0;i<3;i++) assert(!search(7).habit); // no contact
    send.awake=true;
    const f=search(7);
    const view=perception(f,'Dlvl:1',42,'');
    assert.equal(view.text,'At 7, both of you stop counting.');
    assert(view.afterimage && view.split);
    assert.equal(perception({...f,remaining:64},'Dlvl:1',42,'').text,'');
    assert.equal(perception(f,'Dlvl:1',42,'You feel weak.').text,'You feel weak.');
    assert(!search(7).habit);
    assert.match(search(next).habit.voice,next?/At 7 the other voice/:/teeth keep counting to 7/);
    for(let i=0;i<10;i++) assert(!search(7).habit);
  }
});

test('low Sanity alone is enough, but hidden turns and hallucinations are not evidence',()=>{
  const send=play();
  send.echo=[0,0,0,14,0];
  for (const status of ['Hal','Hl','Hallu','']) {
    send('9',COMMAND,'',9);
    assert(!send('s',COMMAND,'',0,'',status?45:0,status).habit);
  }
  for(let i=0;i<5;i++) {
    send('9',COMMAND,'',9);
    assert.equal(!!send('s').habit,i===2);
  }
});
