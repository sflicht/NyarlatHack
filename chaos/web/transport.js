import {TARGET} from './controls.js';

// Native sessions accept one ASCII byte per input boundary. The fragment
// identifies a single game, even if a resumed game uses the same port.
let frame;
window.addEventListener('hashchange', () => location.reload());

async function exchange(key) {
  let expected = frame?.serial;
  if (key) expected++;
  for (;;) {
    let next;
    try {
      const response = await fetch('/frame', {
        method: 'POST',
        headers: {'X-Game': location.hash.slice(1), 'X-Frame': String(frame?.serial ?? 0)},
        body: key
      });
      if (!response.ok) throw new Error();
      next = await response.json();
    } catch {
      throw new Error('Connection lost. Reopen the full link printed by the running game to reconnect.');
    }
    if (next.stale || (expected !== undefined && next.serial !== expected && !next.ended)) {
      throw new Error('The game advanced in another tab. Reload to continue.');
    }
    frame = next;
    if (frame.ready || frame.ended) return frame;
    // A slow turn can take multiple reads. Never repeat the submitted key.
    key = '';
    expected = frame.serial;
    await new Promise(resolve => setTimeout(resolve, 80));
  }
}

export async function start(progress) {
  progress('Opening the game…');
  frame = undefined;
  return exchange('');
}

export async function step(key) {
  if (frame.ended) return frame;
  if (typeof key === 'string') {
    if (key.length !== 1 || key.charCodeAt(0) > 127 || '\x00\x03\x1a'.includes(key)) {
      throw new Error('Use a single game key.');
    }
    return exchange(key);
  }

  // A map selection encodes the game's 1-based x and the visible tty row.
  // Steer the target cursor only while each prompt and movement agree.
  const cell = key - 256;
  if (!Number.isInteger(key) || cell <= 0 || cell >= 21 * 80 || cell % 80 === 0) return frame;
  const x = cell % 80 - 1, y = Math.floor(cell / 80) + 1;
  while (frame.input === TARGET && !frame.ended) {
    const [cx, cy] = frame.cursor;
    const dx = Math.sign(x - cx), dy = Math.sign(y - cy);
    if (!dx && !dy) return exchange('.');
    await exchange('ykuh.lbjn'[4 + 3 * dy + dx]);
    if (frame.input !== TARGET || frame.ended) break;
    if (frame.cursor[0] !== cx + dx || frame.cursor[1] !== cy + dy) break;
  }
  return frame;
}

export function finish(frame, container) {
  const output = frame.lines.join('\n').trim();
  const saved = output.includes('Be seeing you');
  const title = document.createElement('h2');
  title.textContent = saved ? 'Game saved' : 'Session ended';
  const hint = document.createElement('p');
  hint.textContent = saved ? 'Use the command printed in your terminal to resume.' : 'You can close this tab.';
  container.replaceChildren(title, hint);
  if (frame.chronicle) {
    // Nobody should have to ask or download to learn what watched them.
    const heading = document.createElement('h2');
    heading.textContent = 'What watched you';
    const story = document.createElement('ol');
    story.className = 'story';
    for (const [what, details] of frame.chronicle.entries) {
      const item = document.createElement('li');
      const strong = document.createElement('strong');
      strong.textContent = what;
      item.append(strong);
      for (const line of details) {
        const detail = document.createElement('div');
        detail.textContent = line;
        item.append(detail);
      }
      story.append(item);
    }
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([frame.chronicle.page], {type:'text/html'}));
    link.download = 'NyarlatHack.html';
    link.textContent = 'Download chronicle';
    container.append(heading, story, link);
  }
  if (!saved && output) {
    const results = document.createElement('pre');
    results.textContent = output;
    container.append(results);
  }
}
