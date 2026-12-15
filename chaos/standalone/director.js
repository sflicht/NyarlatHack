// NyarlatHack ordinary play. NetHack General Public License.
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
  const stalls = ['','locksmith','bird seller','surgeon','lamplighter','tailor','cobbler','child'];
  const outcomes = {
    accepted:'You traded away 4 Sanity.',
    collected:'You recovered 4 Sanity and sounded the alarm.',
    declined:'You walked away.',
    unavailable:'The stalls were closed.'
  };

  const envelope = n => 'next_use-envelope' + (n === 1 ? '' : '.' + n) + '.json';
  const hex = v => v.toString(16).padStart(16, '0');

  return class Director {
    constructor(FS, restored, legacyMarket=false) {
      this.legacyMarket=legacyMarket;
      this.fs = FS;
      this.offset = this.entries = this.seq = 0;
      this.roots = [];
      this.anchors = new Map();
      this.journal = [];
      this.expires = new Map();
      this.lastOffer = this.sales = this.submitted = 0;
      this.resetCues();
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

    // Reconstruct this short memory from the same public events on restore.
    // Only an admitted rule starts a quiet interval. Declining still counts
    // as a visit, but only actual purchases can summon the child.
    resetCues() {
      this.cues = new Map();
      this.kills = this.prayers = this.doors = 0;
      this.food = this.doorTurn = this.door = undefined;
    }

    cue(value,e,what) {
      // Update the remembered turn, but only a new habit moves to the front.
      if (this.legacyMarket) this.cues.delete(value);
      this.cues.set(value,what+' on turn '+e.turn);
    }

    learn(e) {
      const {event,phase,detail,turn}=e;
      if (event==='ack' && e.status==='accepted') {
        this.submitted++;
        if (e.mutation==='ambient') return;
        this.invoice=undefined;
        if (e.mutation==='night_market') {
          this.invoice=e.id;
          this.lastOffer=e.value;
          const reason=this.cues.get(e.value);
          this.offer={name:stalls[e.value],sanity:e.sanity,reason,
            trades:this.sales,collect:e.value===7};
          if (reason) this.note(e,reason+'. The '+stalls[e.value]+' remembers.');
        }
        this.lastVisit={turn,entries:this.entries};
        this.resetCues();
      }
      if (event==='apply' && phase==='result' && this.invoice && e.last_id===this.invoice) {
        if (!detail.startsWith('market:')) return;
        const result=detail.slice(7);
        if (!Object.hasOwn(outcomes,result)) return;
        if (result==='accepted' && this.lastOffer===7 || result==='collected' && this.lastOffer!==7) return;
        if (result==='accepted') this.sales++;
        if (result==='collected') this.sales=0;
        this.note(e,'The '+stalls[this.lastOffer]+'. '+outcomes[result]);
        this.invoice=undefined;
      }
      if (event==='pray' && detail==='confirmed' && phase==='attempt') {
        this.prayers++;
        this.cue(3,e,'You prayed');
      }
      if (event==='kill' && phase==='attempt' && ++this.kills>=3) this.cue(5,e,'You fought');
      if (!this.legacyMarket && event==='read' && phase==='attempt') this.cue(4,e,'You tried to read');
      if (event==='eat' && phase==='attempt') this.food=turn;
      if (event==='backtrack' && phase==='result') this.cue(6,e,'You doubled back');
    }

    choice() {
      const e=this.event;
      if (!e || this.entries<2 || !e.budget) return;
      if (this.lastVisit && (e.turn-this.lastVisit.turn<150 || this.entries-this.lastVisit.entries<2)) return;
      const {hp,hp_max,power,power_max}=e.vitals||{};
      const hurt=hp>0 && 2*hp<=hp_max;
      const drained=power_max>=6 && 3*power<=power_max;
      if (e.budget>=2) {
        const preferences=[this.sales>=2 && e.sanity<=96 && 7,
          hurt && 3,drained && 4,...Array.from(this.cues.keys()).reverse()];
        const value=preferences.find(n=>n && n!==this.lastOffer && (n===7 || e.sanity>=54));
        if (value) return {mutation:'night_market',value,duration:0,telegraph:12};
      }
      const ready=name=>!(this.expires.get(name)>e.turn);
      if (this.prayers>=2 && e.budget>=3 && e.sanity<=80 && ready('ward_efficacy'))
        return {mutation:'ward_efficacy',value:50,duration:45,telegraph:2};
      if (e.turn-this.food<=150 && 2*hp>hp_max && e.budget>=3 && e.sanity<=90 && ready('hunger_rate'))
        return {mutation:'hunger_rate',value:2,duration:35,telegraph:3};
      if (this.doors>=2 && ready('door_reluctance'))
        return {mutation:'door_reluctance',value:50,duration:150,telegraph:4};
    }

    ingest(e) {
      if (e.seq !== ++this.seq || this.seq > 50000) throw Error('Invalid event sequence or event limit');
      this.latest = e;
      this.learn(e);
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
          if (this.memory===step) this.cue(2,e,'The hound joined you');
          if (this.memory===flight) this.cue(6,e,'The hunt ended');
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
        if (o.stage === 'enabled') return;
        if (o.operation === 'door_open') {
          if (o.stage==='started') this.door={root:e.seq,turn:e.turn,safe:e.safe};
          else if (this.door && this.door.root===o.root_seq && this.door.turn===e.turn && this.door.safe===e.safe) {
            if (o.stage==='notice') this.door.seen=['opened','resisted'].includes(o.fact);
            else if (o.stage==='completed') {
              if (this.door.seen && this.doorTurn!==e.turn) {
                this.doorTurn=e.turn;
                if (++this.doors>=2) this.cue(1,e,'You tried another door');
              }
              this.door=undefined;
            }
          }
          return;
        }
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
              if (r.family==='W') this.cue(2,e,'You whistled');
            }
          }
        }
        return;
      }
      this.event = e;
      if (e.event === 'session') this.roots = [];
      if (['session','level_enter','level_leave','death'].includes(e.event)) this.door=undefined;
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

    whisper() {
      if (this.pending || this.submitted>=48 || (!this.closed && this.has('curio.lua'))) return;
      const offer=this.choice();
      if (!offer) return;
      this.pending={v:1,id:this.event.last_id+1,at:this.event.safe+1,...offer};
      this.write('whisper.json',this.pending);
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
        this.whisper();
      } catch (error) {
        this.done = true;
        console.warn('Offline director stopped', error);
      }
    }
  };
})();
