import assert from 'node:assert/strict';
import test from 'node:test';
import {PICK, MORE, characterMenu, chooseCharacter, readChoices, selectChoice} from '../../chaos/web/controls.js';
const menu=(...lines)=>({lines,input:PICK});
const p1=menu('Pick a role for your character',' a - an Archeologist',' A - an Anachrononaut',' T - a Troubadour','(1 of 2)');
const p2=menu(' w - a Wizard',' * - Random',' q - Quit','(2 of 2)');
const race=menu('Choosing Race          Pick the race of your Wizard',' h - human',' H - half-dragon','(end)');
const gender=menu('Picking Gender         Pick the gender of your human Troubadour',' f - female',' m - male');
const alignment=menu('Pick the alignment of your male human Troubadour',' n - neutral',' c - chaotic');
const heir=menu('Pick the inheritance of your male human Troubadour',' n - No past inheritance');
const prompt={lines:["Shall I pick a character's race, role, gender, alignment and inheritance for yo","u? [ynq]"],input:0};
function script(keys,...frames){
 let sent='';
 return {step:async key=>{sent+=key;assert.equal(sent,keys.slice(0,sent.length));return frames.shift()},done:()=>assert.equal(sent,keys)};
}
test('Wizard shares one visible list with both case-sensitive A shortcuts',async()=>{
 const {step,done}=script('><>w',p2,p1,p2,race);
 const list=await readChoices(p1,step);
 assert.deepEqual(list.items.map(i=>i.key),['a','A','T','w','*','q']);
 assert.equal(await selectChoice(list,'w',step),race);
 assert.equal(characterMenu(race).kind,'race');
 done();
});
test('Quick start checks each prompt and ends at inheritance',async()=>{
 const {step,done}=script('nThmn',p1,race,gender,alignment,heir);
 assert.equal(await chooseCharacter(prompt,'quick',step),heir);
 done();
});
test('A custom start, random and a restored game consume only their own prompts',async()=>{
 const stop={input:MORE,lines:['This is a real game message.']};
 const {step,done}=script('nynT',p1,stop,p1,stop);
 assert.equal(await chooseCharacter(prompt,'custom',step),p1);
 assert.equal(await chooseCharacter(prompt,'random',step),stop);
 assert.equal(await chooseCharacter(stop,'quick',step),stop);
 assert.equal(await chooseCharacter(prompt,'quick',step),stop);
 assert.equal(characterMenu(menu('Inventory:',' a - a Wizard')) ,null);
 done();
});

test('Switching back from text on the last page keeps both pages selectable',async()=>{
 const {step,done}=script('><><A',p2,p1,p2,p1,race);
 const first=await readChoices(p1,step);
 const list=await readChoices(await step('>'),step,first);
 assert.deepEqual(list.items.map(i=>i.key),['a','A','T','w','*','q']);
 assert.equal(await selectChoice(list,'A',step),race);
 done();
});
