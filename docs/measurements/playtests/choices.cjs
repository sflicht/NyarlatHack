// Read the real browser selector without the UI, worker or WebAssembly.
const {readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {runInNewContext} = require('node:vm');
const read = path => readFileSync(resolve(__dirname, '../../../chaos', path), 'utf8');
const pack = {footsteps:read('packs/footsteps.lua'), retrace:read('packs/retrace.lua')};
for (const name of ['bell', 'step', 'blood', 'flight'])
  pack[name] = read('packs/echoes/'+name+'.lua');
const Director = runInNewContext(read('standalone/director.js')+'\nDirector', {ECHO_PACK:pack});
const game = new Director({writeFile() {}}, false);
for (const line of readFileSync(0, 'utf8').trimEnd().split('\n')) {
  game.ingest(JSON.parse(line));
  console.log(JSON.stringify(game.choice() ?? null));
}
