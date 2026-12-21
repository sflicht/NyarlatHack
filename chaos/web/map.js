// Both ports use tty coordinates. Column zero is off the map and row zero
// is reserved for messages.
export function destination(x,y) {
  if (Number.isInteger(x) && Number.isInteger(y) && x>=0 && x<79 && y>=1 && y<=21)
    return 256+80*(y-1)+x+1;
}

// Move the same map point from one finger midpoint to the next.
export function transform({anchor,unit},from,to,ratio) {
  const size=Math.min(96,Math.max(6,Math.round(unit*ratio)));
  return {unit:size,anchor:anchor.map((a,i)=>to[i]-(from[i]-a)*size/unit)};
}

// One gesture owns the map until the last finger lifts. No click listener:
// a synthesized click after travel must never take an extra step.
export function bindMap(map,{view,move,canTravel,mark,select}) {
  const fingers=new Map();
  let start,timer,held;
  const point=e=>{
    const box=map.getBoundingClientRect();
    return [e.clientX-box.left,e.clientY-box.top];
  };
  function snapshot() {
    const [a,b]=fingers.values();
    const mid=b ? [(a[0]+b[0])/2,(a[1]+b[1])/2] : a;
    return {mid,span:b ? Math.max(1,Math.hypot(a[0]-b[0],a[1]-b[1])) : 1};
  }
  function clear() {
    clearTimeout(timer);
    if (held) mark(null);
    held=false;
  }
  function cancel() {
    clear();
    fingers.clear();
    start=null;
  }
  function begin(moving) {
    clear();
    const {mid,span}=snapshot();
    const {anchor,unit}=view();
    const tile=mid.map((p,i)=>Math.floor((p-anchor[i])/unit));
    start={mid,span,anchor,unit,tile,moving};
    if (!moving) {
      timer=setTimeout(()=>{
        held=true;
        if (canTravel(...tile)) mark(tile);
      },450);
    }
  }
  map.oncontextmenu=e=>e.preventDefault();
  map.onpointerdown=e=>{
    if (e.button!==0 || !view()) return;
    map.setPointerCapture(e.pointerId);
    fingers.set(e.pointerId,point(e));
    begin(fingers.size>1);
  };
  map.onpointermove=e=>{
    if (!fingers.has(e.pointerId)) return;
    fingers.set(e.pointerId,point(e));
    const {mid,span}=snapshot();
    if (!start.moving) {
      const drift=Math.hypot(mid[0]-start.mid[0],mid[1]-start.mid[1]);
      if (drift<8) {
        if (mid.some((p,i)=>Math.floor((p-start.anchor[i])/start.unit)!==start.tile[i])) {
          start.crossed=true;
          clear();
        }
        return;
      }
      start.moving=true;
      clear();
    }
    move(transform(start,start.mid,mid,span/start.span),fingers.size>1);
  };
  map.onpointerup=e=>{
    if (!fingers.has(e.pointerId)) return;
    map.onpointermove(e);
    fingers.delete(e.pointerId);
    if (fingers.size) return begin(true);
    const {tile,moving,crossed}=start;
    const travel=held;
    cancel();
    if (!moving && !crossed && view() && (!travel || canTravel(...tile))) select(...tile,travel);
  };
  map.onlostpointercapture=map.onpointercancel=e=>{
    if (fingers.has(e.pointerId)) cancel();
  };
  return cancel;
}
