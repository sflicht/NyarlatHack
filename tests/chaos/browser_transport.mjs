// Run with node --test tests/chaos/browser_transport.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import {COMMAND, EXTENDED, MORE, TARGET, perform} from '../../chaos/web/controls.js';

globalThis.window = {addEventListener() {}};
globalThis.location = {hash: '#private'};
const {start, step} = await import('../../chaos/web/transport.js');

async function connect(t, ...frames) {
  const sent = [];
  t.mock.method(globalThis, 'fetch', async (path, {method, headers, body}) => {
    assert.equal(path, '/frame');
    assert.equal(method, 'POST');
    assert.equal(headers['X-Game'], 'private');
    sent.push([body, headers['X-Frame']]);
    const frame = frames.shift();
    return {ok: !!frame, json: async () => ({ready: true, ...frame})};
  });
  await start(() => {});
  return sent;
}

test('polling does not repeat a key or change the serial', async t => {
  const sent = await connect(t, {serial: 7}, {serial: 8, ready: false}, {serial: 8, input: MORE});
  assert.equal((await step('s')).input, MORE);
  assert.deepEqual(sent, [['', '0'], ['s', '7'], ['', '8']]);
});

test('a stale tab cannot continue a command at another tab’s prompt', async t => {
  const sent = await connect(t, {serial: 0, input: COMMAND}, {serial: 1, input: EXTENDED, arg: 0, stale: true});
  await assert.rejects(perform({input: COMMAND}, {name: 'untrap'}, step), /another tab/);
  assert.deepEqual(sent, [['', '0'], ['#', '0']]);
});

test('a serial jump or lost connection stops input', async t => {
  const sent = await connect(t, {serial: 0}, {serial: 3});
  await assert.rejects(step('h'), /another tab/);
  await assert.rejects(start(() => {}), /Connection lost/);
  assert.equal(sent.length, 3);
});

const target = (serial, x, y) => ({serial, cursor: [x, y], input: TARGET});
const cell = 256 + 80 * (4 - 1) + 13; // tty column 12, row 4

test('a map tap confirms the requested cell only after the cursor arrives', async t => {
  const sent = await connect(t, target(0, 10, 5), target(1, 11, 4), target(2, 12, 4),
    {serial: 3, input: COMMAND});
  await step(cell);
  await step(cell); // The cursor prompt is closed.
  assert.deepEqual(sent, [['', '0'], ['u', '0'], ['l', '1'], ['.', '2']]);
});

for (const next of [target(1, 10, 5), {serial: 1, input: MORE}]) {
  test('stop targeting on ' + (next.input === MORE ? 'a message' : 'a blocked cursor'), async t => {
    const sent = await connect(t, target(0, 10, 5), next);
    assert.equal((await step(cell)).input, next.input);
    assert.deepEqual(sent, [['', '0'], ['u', '0']]);
  });
}
