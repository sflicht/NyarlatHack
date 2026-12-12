let worker, accept, fail;
function waitForFrame() {
  return new Promise((resolve,reject)=>{accept=resolve; fail=reject;});
}
export function start(progress,setup) {
  worker=new Worker('worker.js');
  worker.onerror=()=>fail(Error('The game could not start. Reload to try again.'));
  worker.onmessage=({data})=>{
    if (data.setup) {
      if (location.hash==='#hilda' && !data.slots.some(slot=>slot.key==='hilda'))
        data.slots.unshift({key:'hilda',label:'Play Hilda · Valkyrie · Depth 25'});
      return setup(true,data.slots).then(character=>worker.postMessage({character})).catch(fail);
    }
    if (data.message) return progress(data.message);
    if (data.failure) return fail(Error(data.failure));
    if (data.frame.ended) worker.terminate();
    accept(data.frame);
  };
  return waitForFrame();
}
export function step(key) {
  const reply=waitForFrame();
  worker.postMessage(key);
  return reply;
}
// The downloadable engine record includes admission and delivery counters.
// On screen keep the event and its actual outcome, including unused objects.
export function playerChronicle(lines) {
  const story=[],warnings=new Set();
  for (const raw of lines) {
    const line=raw.trim();
    if (/^Admitted \d+, delivered /.test(line)) break;
    const when=line.match(/^(Turn \d+[^:]*): .+ was admitted\.$/);
    if (when) { story.push('',when[1]); continue; }
    if (line==='Spent at once.') continue;
    if (line.startsWith('Telegraph: ')) {
      if (!warnings.has(line)) story.push(line.slice('Telegraph: '.length));
      warnings.add(line);
      continue;
    }
    const fact=line.replace(/^(Effect: |Ended: |Record: |Delivered: (yes, |no; ))/,'')
      .replace(/ was shown with the telegraph\.$/,'');
    if (fact) story.push(fact[0].toUpperCase()+fact.slice(1));
  }
  return story.join('\n').trim();
}
export function finish(frame,end,enterDream) {
    const title=document.createElement('h2');
    title.textContent=frame.saved?'Game saved':frame.victory?'You ascended':'Run ended';
    const subtitle=end.querySelector('p');
    subtitle.textContent=frame.saved?'Choose your character under Saved games to continue.':'';
    end.prepend(title);
    if (frame.chronicle) {
      const details=document.createElement('details');
      const summary=document.createElement('summary');
      const record=document.createElement('pre');
      const [,turn,,...lines]=frame.chronicle.split('\n');
      summary.textContent='Chronicle · '+turn;
      record.textContent=playerChronicle(lines);
      details.append(summary,record);
      subtitle.replaceWith(details);
    } else end.prepend(document.getElementById('scene'));
    if (frame.vision?.ascended && !frame.saved) {
      const race=document.createElement('p');
      const delta=frame.finalTurn-frame.vision.ascended;
      race.textContent=!frame.victory?'Only your double ascended.'
        :delta===0?'You and your double reached the altar together.'
        :delta<0?'You beat your double by '+(-delta)+(-delta===1?' turn.':' turns.')
        :'Your double reached the altar first. Your ascension is real.';
      title.after(race);
    }
    if (frame.dream) {
      const {label,turn}=frame.dream;
      const again=document.createElement('button');
      again.className='primary';
      again.textContent='Dream again · '+label+' · Turn '+turn;
      const note=document.createElement('p');
      note.textContent=frame.dream.astral
        ? 'Offer the Amulet at the right altar in 64 turns. Only your dream can ascend.'
        : 'Try a different choice for 64 turns. Your ending stays the same.';
      again.onclick=async()=>{
        again.disabled=true;
        await enterDream(frame.dream,note,counterfeit=>{
          again.remove();
          title.textContent=counterfeit?'Counterfeit ascension':'You wake.';
          if (counterfeit) note.textContent=
            'The choir sings in your voice. You ascended in a dream. Your original ending stands.';
          else note.remove();
        });
      };
      title.after(again,note);
    }
    const restart=document.createElement('button');
    restart.textContent=frame.saved?'Saved games':'Play again';
    end.append(restart);
    if (!frame.dream) restart.className='primary';
    restart.onclick=()=>location.reload();
    if (frame.chronicle) {
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([frame.chronicle], {type:'text/plain;charset=utf-8'}));
      link.download='NyarlatHack.txt';
      link.textContent='Download full game record';
      end.append(link);
    }
}
