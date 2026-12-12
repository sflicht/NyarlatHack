// NyarlatHack ordinary play, seed 0. NetHack General Public License.
// The worker calls this only while the game is paused for input. C owns all
// admissions, costs, time limits and effects. Only the host writes proposals.
var Director = (() => {
  // ECHO_PACK is assembled from chaos/packs by the standalone build.
  const {footsteps, retrace, step, blood, bell, flight} = ECHO_PACK;
  const memories = new Map([
    ['bound_trail', step], ['bound_ward', step], ['bound_cost', step],
    ['befriended', step], ['killed', blood], ['expired', flight]
  ]);
  // A second, independent memory can take the last note of any curio.
  // Interpolate only a fixed noun and integers from completed public events.
  // The engine still validates, archives and runs the resulting single module.
  const voices = new Map([['W','whistle'], ['F','drink'], ['P','prayer']]);
  function lastNote(source, anchor) {
    if (!anchor) return source;
    const {voice,turn,sanity,seq}=anchor;
    if (!voices.has(voice) || ![turn,sanity,seq].every(Number.isSafeInteger)
        || turn<0 || turn>2147483647 || sanity<0 || sanity>100 || seq<1) return source;
    return `-- Last note from event ${seq}
local first = (function()
${source}
end)()
local function change(c)
    local n = ${sanity} - c.sanity
    if n < -2 then return -2 elseif n > 2 then return 2 end
    return n
end
return {
    name = first.name,
    inspect = function(c)
        if c.charges ~= 1 then return first.inspect(c) end
        local n = change(c)
        local delta = (n > 0 and "+" or "") .. n
        return "Your ${voices.get(voice)} on turn ${turn}. Return toward Sanity ${sanity}. Last use. Spend one action to request " .. delta .. " Sanity."
    end,
    apply = function(c)
        if c.charges ~= 1 then return first.apply(c) end
        return {text="The sound comes back in your own voice. A little younger.",
                state=c.state, sanity_delta=change(c)}
    end
}
`;
  }
  const omen = {v:1, id:1, mutation:'ambient', value:1, duration:0, telegraph:1, at:1};
  const menu = [
    // name, cost, max sanity, value, max duration, telegraph
    ['ward_efficacy', 3, 80, 50, 50, 2],
    ['hunger_rate', 3, 90, 2, 50, 3],
    ['door_reluctance', 1, 100, 50, 300, 4]
  ];

  // OrdinaryBackend uses Python Random("m1:0:id:at") for each slot.
  // Convert the string and its SHA-512 to little-endian limbs, seed MT19937,
  // and sample high bits with rejection, even for a one-element menu.
  async function slotRandom(label) {
    const seed = new TextEncoder().encode(label);
    const hash = await crypto.subtle.digest('SHA-512', seed);
    const n = 16 + Math.ceil(seed.length / 4);
    const bytes = new Uint8Array(n * 4);
    bytes.set(seed, bytes.length - seed.length - 64);
    bytes.set(new Uint8Array(hash), bytes.length - 64);
    const key = new DataView(bytes.buffer);
    const mt = new Uint32Array(624);
    const mix = (x, a) => Math.imul(x ^ (x >>> 30), a);
    mt[0] = 19650218;
    for (let j = 1; j < 624; j++) mt[j] = mix(mt[j - 1], 1812433253) + j;
    let i = 1;
    for (let k = 0; k < 624 + 623; k++) {
      const j = k % n;
      mt[i] = k < 624
        ? (mt[i] ^ mix(mt[i-1], 1664525)) + key.getUint32(4 * (n - 1 - j)) + j
        : (mt[i] ^ mix(mt[i-1], 1566083941)) - i;
      if (++i === 624) { mt[0] = mt[623]; i = 1; }
    }
    mt[0] = 0x80000000;
    i = 0;
    return size => {
      for (;;) {
        const y = (mt[i] & 0x80000000) | (mt[(i+1)%624] & 0x7fffffff);
        let x = mt[i] = mt[(i+397)%624] ^ (y >>> 1) ^ ((y & 1) ? 0x9908b0df : 0);
        i = (i+1)%624;
        x ^= x >>> 11;
        x ^= (x << 7) & 0x9d2c5680;
        x ^= (x << 15) & 0xefc60000;
        x = (x ^ (x >>> 18)) >>> Math.clz32(size);
        if (x < size) return x;
      }
    };
  }

  const envelope = n => 'next_use-envelope' + (n === 1 ? '' : '.' + n) + '.json';
  const hex = v => v.toString(16).padStart(16, '0');

  return class Director {
    constructor(FS, restored) {
      this.fs = FS;
      this.offset = this.entries = this.seq = 0;
      this.roots = [];
      this.anchors = new Map();
      this.journal = [];
      this.expires = new Map();
      this.submitted = restored ? 0 : 1;
      if (restored) {
        if (![footsteps, retrace].includes(this.read('haunting.lua'))) throw Error('Haunting pack mismatch');
        this.pending = JSON.parse(this.read('whisper.json'));
      } else {
        this.write('haunting.lua', retrace);
        this.write('whisper.json', omen);
        this.pending = omen;
      }
    }

    has(name) { return this.fs.analyzePath('/run/' + name).exists; }
    read(name) { return this.fs.readFile('/run/' + name, {encoding:'utf8'}); }
    write(name, value) {
      this.fs.writeFile('/run/' + name, typeof value === 'string' ? value : JSON.stringify(value),
                        {mode:0o600});
    }
    rows(name) {
      const raw = this.has(name) && this.read(name);
      return raw ? raw.trimEnd().split('\n').map(line => JSON.parse(line)) : [];
    }

    note(e,text) {
      this.journal.push([e.turn,text]);
      if (this.journal.length>16) this.journal.shift();
    }

    anchor(e,voice) {
      if (!this.anchors.has(voice)) this.anchors.set(voice, {voice,turn:e.turn,sanity:e.sanity,seq:e.seq});
    }

    ingest(e) {
      if (e.seq !== ++this.seq || this.seq > 50000) throw Error('Invalid event sequence or event limit');
      this.latest = e;
      // Only the engine can close the hunt. A kill *attempt*, a missing
      // monster, and an interrupted whistle are not evidence of an outcome.
      if (e.event === 'pray' && e.detail === 'confirmed') this.anchor(e,'P');
      if (e.event === 'backtrack' && !this.retraced) {
        this.retraced = true;
        this.note(e,'You doubled back over your own tracks.');
      }
      if (e.event === 'haunting' && e.phase === 'result') {
        if (e.detail === 'accepted') {
          this.hunting = true;
          this.note(e,'Something learned the rhythm of your footsteps.');
        }
        if (this.hunting && memories.has(e.detail)) {
          this.memory = memories.get(e.detail);
          const entry = {
            bound_cost:'You gave up 2 Sanity. The hound joined your pack.',
            bound_ward:'The Elder Sign paid the toll. The hound joined your pack.',
            bound_trail:'Two tracks fit one print. The hound joined your pack.',
            befriended:'You befriended the echo hound.',
            killed:'The echo hound died during the hunt.',
            expired:'The hunt ended. You can no longer bargain with the hound.'
          }[e.detail];
          if (entry) this.note(e,entry);
          this.hunting = false;
        }
      }
      if (e.event === 'curio' && ['admitted','expired','rejected'].includes(e.detail))
        this.closed = true;
      if (e.event === 'curio' && e.detail === 'admitted')
        this.note(e,'An uncanny curio may appear on a later floor.');
      if (e.event === 'curio') {
        const m = /^applied requested=(-?\d+) actual=(-?\d+)$/.exec(e.detail);
        if (m) {
          const n = Number(m[2]);
          this.note(e, 'A note from the curio. ' + (n===0 ? 'Sanity unchanged.' : 'Sanity ' + (n>0?'+':'')+n+'.'));
        }
      }
      if (e.event === 'observation') {
        const o = e.observation;
        if (o.stage === 'enabled' || o.operation === 'door_open') return;
        if (o.stage === 'started') {
          this.roots.push({root:e.seq});
          if (this.roots.length > 32) this.roots.shift();
        } else {
          const r = this.roots.at(-1);
          if (!r || r.root !== o.root_seq) throw Error('Missing observation root');
          if (o.stage === 'notice') {
            r.notice_seq = e.seq;
            if (o.operation === 'whistling' && /^sound_(high|shrill|normal|strange|humming)$/.test(o.fact)) r.family = 'W';
            if (o.operation === 'fountain_drink' && o.fact === 'water_refreshed') r.family = 'F';
          } else if (o.stage === 'completed') {
            r.end = e;
            if (r.family) {
              if (!this.anchors.has(r.family))
                this.note(e,r.family==='W'?'You heard the whistle.':'You drank refreshing water.');
              this.anchor(e,r.family);
            }
          }
        }
        return;
      }
      this.event = e;
      if (e.event === 'session') this.roots = [];
      if (e.event === 'safe_point' && e.detail === 'level_enter') this.entries++;
      if (e.event === 'death' && e.phase === 'result') this.done = true;
      if (e.event === 'ack') {
        if (e.status === 'accepted' && e.expires) this.expires.set(e.mutation, e.expires);
        if (this.pending && Object.keys(this.pending).every(k => k === 'v' || e[k] === this.pending[k]))
          this.pending = null;
      }
    }

    remember() {
      if (this.closed || this.hunting || this.has('curio.lua')) return;
      const source = this.memory || (this.entries >= 2 && this.anchors.has('W') && bell);
      if (!source) return;
      const anchor = Array.from(this.anchors.values()).find(a=>source!==bell || a.voice!=='W');
      this.write('curio.lua', lastNote(source,anchor));
    }

    async whisper() {
      // Leave the next safe point free for a curio that is still waiting.
      if (!this.closed && this.has('curio.lua')) return;
      const e = this.event;
      if (!e || this.entries < 2 || this.pending || this.chosen === e.safe) return;
      const options = menu.filter(([name,cost,max]) => e.budget >= cost && e.sanity <= max
        && !(this.expires.get(name) > e.turn));
      if (!options.length) {
        const c = e.cosmetic;
        if (c.seen !== 7 && (!c.seen || e.turn - c.last_turn >= 50)) this.chosen = e.safe;
        return;
      }
      if (this.submitted >= 12) { this.done = true; return; }
      this.chosen = e.safe;
      const id = e.last_id + 1, at = e.safe + 1;
      const pick = await slotRandom(`m1:0:${id}:${at}`);
      const [mutation,,,value,max,telegraph] = options[pick(options.length)];
      this.pending = {v:1, id, at, mutation, value, duration:1+pick(max), telegraph};
      this.write('whisper.json', this.pending);
      this.submitted++;
    }

    nextUse() {
      if (!this.roots.length || !this.has('next_use-schedule.jsonl')) return;
      const closed = this.rows('next_use-lifecycle.jsonl');
      const n = closed.length + 1;
      if (n > 3 || this.has(envelope(n))) return;
      for (const [i, row] of closed.entries()) {
        if (row.program_ordinal !== i+1 || row.program_id !== JSON.parse(this.read(envelope(i+1))).id
            || row.terminal_seq > this.seq) return;
      }
      const {safe,last_id} = this.latest;
      const after = closed.at(-1)?.terminal_seq ?? 0;
      const ready = this.rows('next_use-schedule.jsonl').filter(row => {
        // A newer qualifying notice supersedes the previous family origin
        // even when its action is still unfinished.
        const r = this.roots.findLast(r => r.family === row.family);
        return r?.end && r.root === row.root && r.notice_seq === row.notice_seq
          && r.end.seq === row.end_seq && row.end_seq > after
          && r.end.safe === safe && r.end.last_id === last_id;
      });
      if (!ready.length) return;
      const felt = n > 1 && this.rows('next_use-felt.jsonl').at(-1);
      const prefer = felt && (felt.family === 1 ? 'W' : 'F');
      const {family,level_dlevel,level_dnum,move,root,notice_seq,end_seq} =
        ready.find(row => row.family === prefer) || ready[0];
      const {dev,ino} = this.fs.stat('/run');
      const run = (hex(dev) + hex(ino)).repeat(2);
      // Random(0) selects the effect on first use. Recurrences require it.
      const w = family === 'W', fact = w ? 'ordinary_whistle' : 'water_refreshed';
      const op = w ? 'whistle_ring' : 'fountain_refresh';
      const source = `return {
  on_action = function(context)
    return {next_use_intent_v=2, op="${op}", state=0}
  end
}
`;
      this.write(envelope(n), {
        at:safe+1, cost:1, id:last_id+1, next_use_program_v:w ? 4 : 3, operations:[family],
        origin_refs:[{end_seq,fact,family,level_dlevel,level_dnum,move,notice_seq,root,run}],
        source, source_sha256:w ? 'e5a38b134089138d949e2642d313dd87d4e295db0eae84e4c2f5cd292d4cc882'
                                : '93bb3d6c3a30a91cf2d75f8c937c30724a14575f2ff37c7214093920fc99bc1c',
        telegraph:w ? 'next-use-v4-Wr' : 'next-use-v3-F', ttl:n === 1 ? 100 : 300,
        uses:2, variant:0, w_effect:w ? 'ring' : undefined
      });
    }

    async tick() {
      if (this.done || !this.has('events.jsonl')) return;
      try {
        const fs = this.fs, path = '/run/events.jsonl', size = fs.stat(path).size;
        if (size === this.offset) return;
        if (size < this.offset || size > 16 * 1024 * 1024) throw Error('Event history limit or truncation');
        const data = new Uint8Array(size - this.offset);
        const file = fs.open(path, 'r');
        try { fs.read(file, data, 0, data.length, this.offset); }
        finally { fs.close(file); }
        const end = data.lastIndexOf(10);
        if (end < 0) return;
        for (const line of new TextDecoder().decode(data.subarray(0,end)).split('\n'))
          this.ingest(JSON.parse(line));
        this.offset += end + 1;
        if (this.done || this.offset < size) return;
        this.remember();
        this.nextUse();
        await this.whisper();
      } catch (error) {
        this.done = true;
        console.warn('Offline director stopped', error);
      }
    }
  };
})();
