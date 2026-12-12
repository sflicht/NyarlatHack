let worker, accept, fail;
function waitForFrame() {
  return new Promise((resolve,reject)=>{accept=resolve; fail=reject;});
}
export function start(progress,setup) {
  worker=new Worker('worker.js');
  worker.onerror=()=>fail(Error('The game could not start. Reload to try again.'));
  worker.onmessage=({data})=>{
    if (data.setup) return setup(true,data.slots).then(character=>worker.postMessage({character})).catch(fail);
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
export function finish(frame,end,enterDream) {
    const title=document.createElement('h2');
    title.textContent=frame.saved?'Game saved':'Run ended';
    const subtitle=end.querySelector('p');
    subtitle.textContent=frame.saved?'Choose your character under Saved games to continue.':'';
    end.prepend(title);
    if (frame.chronicle) {
      const record=document.createElement('pre');
      record.textContent=frame.chronicle.split('\n').slice(3).join('\n').trim();
      subtitle.replaceWith(record);
    } else end.prepend(document.getElementById('scene'));
    if (frame.dream) {
      const {label,turn}=frame.dream;
      const again=document.createElement('button');
      again.className='primary';
      again.textContent='Dream again · '+label+' · Turn '+turn;
      const note=document.createElement('p');
      note.textContent='Try a different choice for 64 turns. Your ending stays the same.';
      again.onclick=async()=>{
        again.disabled=true;
        await enterDream(frame.dream,note);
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
      link.textContent='Download chronicle';
      end.append(link);
    }
}
