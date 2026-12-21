// Replay one branch with the standalone worker's actual input checks.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {runInThisContext} = require('node:vm');
const {gunzipSync} = require('node:zlib');

const [web, branch, engine = 'fast'] = process.argv.slice(2);
assert(web && ['paid', 'trail'].includes(branch) && ['fast', 'engine'].includes(engine),
  'Usage: node replay.cjs WEB_DIRECTORY paid|trail [fast|engine]');
const read = path => readFileSync(resolve(__dirname, path));
const asset = path => readFileSync(resolve(web, path));
global.createHack = require(resolve(web, engine + '.js'));
for (const script of ['screen.js', 'director.js', 'run.js'])
  runInThisContext(asset(script).toString(), {filename:script});

const run = JSON.parse(gunzipSync(read('pip.json.gz')));
const rows = run.common.concat(run[branch]);
for (const row of rows) row.random = row.random.map(block => Buffer.from(block, 'base64'));
const log = new InputLog(rows);
const prompts = (read('common.jsonl').toString() + read(branch+'/prompts.jsonl'))
  .trimEnd().split('\n');
assert.equal(rows.length, prompts.length);
process.exitCode = 1; // A stalled engine must not silently pass.
startGame({
  name:run.name, pet:run.pet, log,
  wasmBinary:gunzipSync(asset(engine === 'fast' ? 'fast.bin' : 'game.bin')),
  data:gunzipSync(asset('levels.bin')),
  onFrame(frame, fs) {
    log.check(frame);
    const prompt = JSON.stringify({prompt:log.index, key:log.row.key, input:frame.input,
      message:frame.lines[0].trim(), status:frame.lines[23].trim()});
    assert.equal(prompt, prompts[log.index-1]);
    console.log(prompt);
    if (log.replaying) {
      const key = rows[log.index].key;
      log.begin(key);
      return key;
    }
    for (const file of ['events.jsonl', 'whispers.jsonl']) {
      const expected = file === 'events.jsonl' ? gunzipSync(read(branch+'/'+file+'.gz')) : read(branch+'/'+file);
      assert.deepEqual(Buffer.from(fs.readFile('/run/'+file)), expected, file);
    }
    console.error(branch, log.index, 'prompts verified, both streams identical');
    process.exit(0);
  },
  onFinish() { throw Error('Unexpected early game end'); },
  onFail(error) { throw error; }
});
