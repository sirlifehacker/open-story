/* ---------- sizes: one picture, two shapes ---------- */
// The picture fills its area while you look down on the place and closes to the shape of the film gate when you step
// inside. During the flight the canvas keeps its full size and the frame crops it, so nothing is rebuilt mid-move.
const view={b:0,fx:0,phase:null,t:0};
const box={sw:900,sh:600,gw:900,gh:377},cv={w:0,h:0};
const stg={ppm:30,scx:450,scy:300,bx:0,bz:0,c:1,s:0,rot:0,Hc:39,w0:[0,0]};
const BIRD_FOV=24*Math.PI/180;
const viewEl=$('#view'),appEl=$('#app');
const TQ=window.THREE?{e:new THREE.Euler(),q:new THREE.Quaternion(),qb:new THREE.Quaternion(-Math.SQRT1_2,0,0,Math.SQRT1_2),qo:new THREE.Quaternion(),down:new THREE.Quaternion(-Math.SQRT1_2,0,0,Math.SQRT1_2),up:new THREE.Vector3(0,1,0)}:null;
let quality=1,vfVisible=true,fitT=0;
function el(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
const n1=v=>v.toFixed(1);
// the map: world metres to screen pixels, turned sideways for long narrow places when the screen is wide
const toScreen=(x,z)=>{const dx=x-stg.bx,dz=z-stg.bz;return[stg.scx+(dx*stg.c-dz*stg.s)*stg.ppm,stg.scy+(dx*stg.s+dz*stg.c)*stg.ppm];};
const toWorld=(px,py)=>{const u=(px-stg.scx)/stg.ppm,v=(py-stg.scy)/stg.ppm;return[stg.bx+u*stg.c+v*stg.s,stg.bz-u*stg.s+v*stg.c];};
const sdir=(wx,wz)=>[wx*stg.c-wz*stg.s,wx*stg.s+wz*stg.c];
function measure(){const aw=Math.max(240,viewEl.clientWidth),ah=Math.max(160,viewEl.clientHeight),rt=34,rb=62,b=LOC.meta.bounds;
  box.sw=aw;box.sh=ah;
  if(S.aspect>=aw/ah){box.gw=aw;box.gh=Math.round(aw/S.aspect);}else{box.gh=ah;box.gw=Math.round(ah*S.aspect);}
  const wx=b.x1-b.x0,wz=b.z1-b.z0,turn=!!LOC.meta.turn&&aw/ah>1.2;stg.rot=turn?-Math.PI/2:0;stg.c=Math.cos(stg.rot);stg.s=Math.sin(stg.rot);
  const ex=(turn?wz:wx)+1.9,ey=(turn?wx:wz)+1.2;
  stg.ppm=Math.min((aw-20)/ex,(ah-rt-rb)/ey,150);stg.bx=(b.x0+b.x1)/2;stg.bz=(b.z0+b.z1)/2;stg.scx=aw/2;stg.scy=rt+(ah-rt-rb)/2;
  stg.w0=toWorld(aw/2,ah/2);stg.Hc=(ah/2)/stg.ppm/Math.tan(BIRD_FOV/2);
  if(TQ)TQ.qb.setFromAxisAngle(TQ.up,stg.rot).multiply(TQ.down);}
function cardBox(mode){vf.style.width=(mode==='scene'?box.gw:box.sw)+'px';vf.style.height=(mode==='scene'?box.gh:box.sh)+'px';}
function canvasBox(mode){const c=$('#gl');cv.w=mode==='scene'?box.gw:box.sw;cv.h=mode==='scene'?box.gh:box.sh;c.style.width=cv.w+'px';c.style.height=cv.h+'px';}
function fitGL(){if(!GL||cv.w<4)return;const dpr=Math.min(window.devicePixelRatio||1,2);
  let w=Math.min(cv.w*dpr,1600)*quality,h=w*cv.h/cv.w;if(h>1080){w=w*1080/h;h=1080;}
  w=Math.max(64,Math.round(w)&~3);h=Math.max(64,Math.round(h)&~3);if(w!==GL.W||h!==GL.H)GL.resize(w,h);}
// the area changed size: a tray opened, or the window did. In the scene the picture only scales, so its buffer can wait.
function relayout(now){measure();if(view.phase)return;cardBox(S.mode);canvasBox(S.mode);drawStageStatic();uiDirty=true;
  clearTimeout(fitT);if(now||S.mode==='stage')fitGL();else fitT=setTimeout(fitGL,220);}
function setModeClasses(){const sc=S.mode==='scene'&&!view.phase,st=S.mode==='stage'&&!view.phase;
  vf.classList.toggle('scene',sc);appEl.classList.toggle('scene',sc);appEl.classList.toggle('stage',st);appEl.classList.toggle('fly',!!view.phase);
  $('#promptBtn').className='pill '+(S.mode==='scene'||view.phase==='in'?'prim':'line');}
function enterScene(){if(view.phase||S.mode==='scene')return;closePops();measure();view.phase='in';view.t=0;vf.classList.add('anim');setModeClasses();cardBox('scene');$('#coach').classList.add('gone');snd('thunk');}
function leaveScene(){if(view.phase||S.mode==='stage')return;if(take)endTake();closePops();
  const go=()=>{if(view.phase||S.mode!=='scene')return;measure();cardBox('scene');canvasBox('scene');view.phase='pre';view.t=0;snd('tick');};
  if(tool){setTool(null);setTimeout(go,360);}else go();}
function stepView(dt){
  if(view.phase==='in'){view.t+=dt/(reduceMotion?.01:1.25);view.b=smooth(.12,1,Math.min(1,view.t));
    if(view.t>=1){view.phase=null;view.b=1;S.mode='scene';vf.classList.remove('anim');canvasBox('scene');fitGL();setModeClasses();hintShow();dirty();}}
  else if(view.phase==='pre'){view.fx=Math.max(0,view.fx-dt/.2);
    if(view.fx<=0){view.phase='out';view.t=0;canvasBox('stage');fitGL();vf.classList.add('anim');setModeClasses();cardBox('stage');}}
  else if(view.phase==='out'){view.t+=dt/(reduceMotion?.01:1.05);view.b=1-smooth(0,.92,Math.min(1,view.t));
    if(view.t>=1){view.phase=null;view.b=0;S.mode='stage';vf.classList.remove('anim');setModeClasses();dirty();}}
  else if(S.mode==='scene')view.fx=Math.min(1,view.fx+dt/.45);
}

/* ---------- takes ---------- */
let take=null;
function applyMove(id,st,t,sh){switch(id){
  case'push':st.dist*=lerp(1,.55,t);break;case'pull':st.dist*=lerp(1,1.9,t);break;
  case'truckL':st.truck-=1.5*t;break;case'truckR':st.truck+=1.5*t;break;
  case'arcL':st.az-=.65*t;break;case'arcR':st.az+=.65*t;break;
  case'craneUp':st.height+=1.8*t;break;case'craneDn':st.height=lerp(st.height,Math.max(.3,st.height-1.05),t);break;
  case'tiltUp':st.tilt+=.16*t;break;
  case'whip':{const u=t-1,e=sh.support==='shoulder'?1+2.2*u*u*u+1.2*u*u:1-Math.pow(1-t,3);st.pan-=.55*e;break;}
  case'rack':if(t>0)st.focusT=st.focusT==='B'?null:'B';break;
  case'crash':st.fmul*=lerp(1,2.4,1-Math.pow(1-t,3));break;
  case'vertigo':st.dist*=lerp(1,.5,t);st.fmul*=lerp(1,.5,t);break;}}
function rollLabel(t){const b=$('#rollBtn');if(b)b.textContent=t;}
function rollWith(moves,preview){const sh=cur(),G=GENRES[S.genre];const segs=moves.map(id=>({id,dur:MV[id].secs||MV[id].dur*G.tempo*(preview?.55:1)}));if(!segs.length)segs.push({id:'hold',dur:2.6});
  take={t:0,segs,st:baseSt(sh),preview:!!preview};if(!preview){rollLabel('Cut');vf.classList.add('rolling');$('#rec').classList.add('on');$('#ovState').textContent='REC';hideHint();}}
function roll(){if(S.mode!=='scene'||view.phase)return;if(take&&!take.preview){endTake();return;}rollWith(cur().moves,false);}
function endTake(){const pv=take&&take.preview;take=null;live.black=pv?0:.7;live.last=null;live.mb=0;rollLabel('Roll');vf.classList.remove('rolling');$('#rec').classList.remove('on');$('#ovState').textContent='STBY';$('#ovTc').textContent='01:00:00:00';}
function stepTake(dt){const sh=cur();take.t+=dt;const st=baseSt(sh);let acc=0;for(const sg of take.segs){const lt=clamp((take.t-acc)/sg.dur,0,1);if(lt>0)applyMove(sg.id,st,lt,sh);acc+=sg.dur;}take.st=st;
  if(!take.preview){const fr=Math.floor(take.t*24),ss=Math.floor(fr/24),ff=fr%24;$('#ovTc').textContent='01:00:'+String(ss).padStart(2,'0')+':'+String(ff).padStart(2,'0');}
  if(take.t>acc+(take.preview?.5:.9))endTake();}

/* ---------- the stage, from above ---------- */
const HEIGHTS=[['Floor',.4],['Seated',1.1],['Eye level',1.55],['High',2.7]];
const CAM_SVG='<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 8h10a1.5 1.5 0 0 1 1.5 1.5v6A1.5 1.5 0 0 1 15 17H5a1.5 1.5 0 0 1-1.5-1.5v-6A1.5 1.5 0 0 1 5 8zM7.5 3h5l1 4h-7z"/></svg>';
const X_SVG='<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
const P2=p=>n1(p[0])+' '+n1(p[1]);
function polyOf(r){return[toScreen(r.x0,r.z0),toScreen(r.x1,r.z0),toScreen(r.x1,r.z1),toScreen(r.x0,r.z1)];}
function rectSvg(r,attrs){const q=polyOf(r);return'<path d="M'+q.map(P2).join('L')+'Z" '+attrs+'/>';}
function textSvg(x,z,t,size,op){const p=toScreen(x,z);return'<text x="'+n1(p[0])+'" y="'+n1(p[1]+3)+'" text-anchor="middle" font-family="Barlow,sans-serif" font-size="'+size+'" letter-spacing="2.5" fill="rgba(255,255,255,'+op+')">'+t+'</text>';}
function drawStageStatic(){const s=$('#stageSvg'),m=LOC.meta;s.setAttribute('viewBox','0 0 '+box.sw+' '+box.sh);let h='';
  h+=rectSvg(m.bounds,'fill="rgba(6,6,7,.34)" stroke="rgba(255,255,255,.14)" stroke-linejoin="round"');
  if(LOC.id==='hall'){const H=HALL;
    h+=rectSvg({x0:-H.hw,x1:H.hw,z0:H.zF,z1:H.stageZ},'fill="rgba(255,255,255,.035)"');
    const a=toScreen(H.screen.x0,H.zF+.1),b=toScreen(H.screen.x1,H.zF+.1);h+='<path d="M'+P2(a)+'L'+P2(b)+'" stroke="rgba(255,255,255,.55)" stroke-width="2"/>'+textSvg(0,H.zF+.75,'SCREEN',9,.4);
    H.rows.forEach((r,ri)=>{[-1,1].forEach(side=>{for(let i=0;i<6;i++){const x=side*(H.aisle+H.pitch/2+H.pitch*i);h+=rectSvg({x0:x-.23,x1:x+.23,z0:r-.3,z1:r+.26},'fill="rgba(255,255,255,.035)" stroke="rgba(255,255,255,.17)" stroke-linejoin="round"');}
      h+=textSvg(side*(H.blockX+.36),r,ROWN[ri],8.5,.3);});});}
  (m.lines||[]).forEach(l=>{h+='<path d="M'+P2(toScreen(l[0],l[1]))+'L'+P2(toScreen(l[2],l[3]))+'" stroke="rgba(255,255,255,.3)" stroke-width="1.2"/>';});
  (m.solids||[]).forEach(r=>{h+=rectSvg(r,'fill="rgba(255,255,255,.05)" stroke="rgba(255,255,255,.22)" stroke-linejoin="round"');});
  (m.labels||[]).forEach(l=>{h+=textSvg(l.x,l.z,String(l.text).toUpperCase(),9,.42);});
  s.innerHTML=h+'<g id="stageDyn"></g>';}
function drawStageDyn(){const g=$('#stageDyn');if(!g)return;const sh=cur(),o=opt(sh),p=stg.ppm,c=toScreen(sh.x,sh.z),X=c[0],Y=c[1],half=Math.min(o.hfov/2,1.4),far=Math.min(9.5,Math.max(3,(LOC.meta.bounds.z1-LOC.meta.bounds.z0)*.55)),Lp=far*p;
  const ray=(a,l)=>{const d=sdir(Math.sin(a),-Math.cos(a));return n1(X+d[0]*l)+' '+n1(Y+d[1]*l);},fd=clamp(subjDist(sh),.3,far)*p;
  let h='<defs><radialGradient id="wg" gradientUnits="userSpaceOnUse" cx="'+n1(X)+'" cy="'+n1(Y)+'" r="'+n1(Lp)+'"><stop offset="0" stop-color="#f0a43a" stop-opacity=".36"/><stop offset="1" stop-color="#f0a43a" stop-opacity="0"/></radialGradient></defs>';
  h+='<path d="M'+n1(X)+' '+n1(Y)+'L'+ray(sh.yaw-half,Lp)+'A'+n1(Lp)+' '+n1(Lp)+' 0 0 1 '+ray(sh.yaw+half,Lp)+'Z" fill="url(#wg)"/>';
  h+='<path d="M'+ray(sh.yaw-half,Lp*.8)+'L'+n1(X)+' '+n1(Y)+'L'+ray(sh.yaw+half,Lp*.8)+'" fill="none" stroke="rgba(240,164,58,.55)" stroke-width="1"/>';
  h+='<path d="M'+ray(sh.yaw-half,fd)+'A'+n1(fd)+' '+n1(fd)+' 0 0 1 '+ray(sh.yaw+half,fd)+'" fill="none" stroke="#73cbc5" stroke-width="1.6"/>';
  g.innerHTML=h;}
const tokEls=new Map();let drag=null;
const entOf=key=>{const k=key.split(':');return k[0]==='p'?personOf(k[1]):k[0]==='o'?S.props.find(x=>x.id===k[1]):null;};
const selEnt=()=>personOf(S.sel)||S.props.find(x=>x.id===S.sel)||null;
function relock(sh){if(sh.lock!==false){const p=personOf(sh.focus);if(p)aimAt(sh,p);}}
function stageWorld(ev){const r=vf.getBoundingClientRect();return toWorld(ev.clientX-r.left,ev.clientY-r.top);}
function bindTok(e){
  e.addEventListener('pointerdown',ev=>{if(S.mode!=='stage'||view.phase)return;ev.preventDefault();closePops();$('#coach').classList.add('gone');const key=e.dataset.key,k=key.split(':');
    if(k[0]==='g'){S.cur=clamp(+k[1],0,S.shots.length-1);S.sel='cam';clearSegs();snd('tick');dirty();return;}
    try{e.setPointerCapture(ev.pointerId);}catch(_){ }
    if(k[0]==='p'||k[0]==='o')S.sel=k[1];else if(key==='cam'||key==='aim')S.sel='cam';
    const w=stageWorld(ev),t=key==='cam'?cur():entOf(key);drag={key,off:t?[t.x-w[0],t.z-w[1]]:[0,0]};dirty();});
  e.addEventListener('pointermove',ev=>{if(!drag||drag.key!==e.dataset.key)return;const w=stageWorld(ev),sh=cur(),key=drag.key;
    if(key==='aim'){sh.yaw=Math.atan2(w[0]-sh.x,-(w[1]-sh.z));sh.lock=false;}
    else if(key==='rot'){const t=selEnt();if(t)t.rot=Math.atan2(w[0]-t.x,w[1]-t.z);}
    else if(key==='cam'){const f0=floorY(sh.x,sh.z);sh.x=w[0]+drag.off[0];sh.z=w[1]+drag.off[1];sh.h+=floorY(sh.x,sh.z)-f0;clampCam(sh);relock(sh);}
    else{const t=entOf(key);if(t){const wx=w[0]+drag.off[0],wz=w[1]+drag.off[1];if(seatOf(t))seatAt(t,wx,wz);else{const f=freeSpot(wx,wz);t.x=f[0];t.z=f[1];}S.shots.forEach(relock);}}
    dirty();});
  const up=()=>{if(drag&&drag.key===e.dataset.key){drag=null;snd('tick');}};
  e.addEventListener('pointerup',up);e.addEventListener('pointercancel',up);
  e.addEventListener('keydown',ev=>{const k={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[ev.key];if(!k||S.mode!=='stage')return;ev.preventDefault();
    const key=e.dataset.key,sh=cur(),st=.25,d=[(k[0]*stg.c+k[1]*stg.s)*st,(-k[0]*stg.s+k[1]*stg.c)*st];
    if(key==='cam'){sh.x+=d[0];sh.z+=d[1];clampCam(sh);relock(sh);}else if(key==='aim'){sh.yaw+=k[0]*.1;sh.lock=false;}else if(key==='rot'){const t=selEnt();if(t)t.rot-=k[0]*.15;}
    else{const t=entOf(key);if(t){if(seatOf(t))seatStep(t,d[0],d[1]);else{const f=freeSpot(t.x+d[0],t.z+d[1]*(LOC.id==='hall'&&inBlock(t.x)?4.8:1));t.x=f[0];t.z=f[1];}S.shots.forEach(relock);}}dirty();});
}
function token(key,cls,label,make){let e=tokEls.get(key);if(!e){e=el('button','tok '+cls);e.type='button';e.dataset.key=key;if(make)make(e);$('#toks').appendChild(e);tokEls.set(key,e);bindTok(e);}e._seen=true;if(label)e.setAttribute('aria-label',label);return e;}
const at=(e,x,z,off)=>{const p=toScreen(x,z);e.style.left=n1(p[0]+(off?off[0]:0))+'px';e.style.top=n1(p[1]+(off?off[1]:0))+'px';};
const sang=(wx,wz)=>{const d=sdir(wx,wz);return Math.atan2(d[0],-d[1]);};
function layoutStage(){
  tokEls.forEach(e=>{e._seen=false;});const sh=cur();
  S.shots.forEach((s,i)=>{if(i===S.cur)return;const e=token('g:'+i,'ghostcam','Camera '+shotId(i)+'. Select it.');e.textContent=shotId(i);at(e,s.x,s.z);});
  S.props.forEach(p=>{const e=token('o:'+p.id,'prop',PROPDEF[p.type].name+', '+zoneOf(p.x,p.z)+'. Drag to move.');e.textContent=PROPDEF[p.type].short;at(e,p.x,p.z);e.classList.toggle('sel',S.sel===p.id);});
  S.people.forEach(p=>{const e=token('p:'+p.id,'person',pLabel(p)+(p.pose==='sit'?', sitting '+sitText(p):', '+zoneOf(p.x,p.z))+'. Drag to move.',n=>{n.appendChild(el('span','nose'));n.appendChild(el('span','nm'));});
    at(e,p.x,p.z);e.style.backgroundImage='url('+CAST[p.who].avatar+')';e.classList.toggle('sel',S.sel===p.id);e.classList.toggle('sit',p.pose==='sit');e.classList.toggle('inseat',!!seatOf(p));
    e.firstChild.style.transform='rotate('+sang(Math.sin(p.rot),Math.cos(p.rot)).toFixed(3)+'rad) translateY(-23px)';e.lastChild.textContent=pLabel(p);});
  const cd=sdir(Math.sin(sh.yaw),-Math.cos(sh.yaw)),c=token('cam','cam','Camera '+shotId(S.cur)+'. Drag to move.',n=>{n.innerHTML=CAM_SVG;});at(c,sh.x,sh.z);c.firstChild.style.transform='rotate('+Math.atan2(cd[0],-cd[1]).toFixed(3)+'rad)';c.classList.toggle('sel',S.sel==='cam');
  const t=selEnt();
  if(t&&seatOf(t)){}
  else if(t){const d=sdir(Math.sin(t.rot),Math.cos(t.rot)),r=token('rot','handle','Turn '+(personOf(S.sel)?pLabel(t):PROPDEF[t.type].name)+'. Drag around it.');at(r,t.x,t.z,[d[0]*34,d[1]*34]);}
  else{const a=token('aim','handle aim','Aim the camera. Drag around it.');at(a,sh.x,sh.z,[cd[0]*62,cd[1]*62]);}
  tokEls.forEach((e,k)=>{if(!e._seen){e.remove();tokEls.delete(k);}});
  drawStageDyn();
  // one small bar for whatever is selected, with the two or three things you can do to it
  const ctx=$('#ctx');ctx.textContent='';
  const p=personOf(S.sel),pr=S.props.find(x=>x.id===S.sel);
  const act=(label,fn)=>{const b=el('button','act',label);b.type='button';b.addEventListener('click',fn);ctx.appendChild(b);};
  const bin=(label,fn)=>{const b=el('button','x');b.type='button';b.setAttribute('aria-label',label);b.title=label;b.innerHTML=X_SVG;b.addEventListener('click',fn);ctx.appendChild(b);};
  const pick=(label,opts,val,fn)=>{const l=el('label','pick');l.appendChild(el('span',null,label));const s=document.createElement('select');s.id='pick'+label.replace(/\W/g,'');
    opts.forEach(o=>{const e=el('option',null,o[1]);e.value=o[0];if(o[2])e.disabled=true;s.appendChild(e);});s.value=val;s.addEventListener('change',()=>fn(s.value));l.appendChild(s);ctx.appendChild(l);};
  if(p){ctx.appendChild(el('b',null,pLabel(p)));
    if(p.pose==='sit'||canSit(p.who))act(p.pose==='sit'?'Stand up':'Sit down',()=>{if(p.pose==='sit')standUp(p);else sitDown(p);S.shots.forEach(relock);snd('tick');note(pLabel(p)+' '+whereText(p)+'.');dirty();});
    if(!seatOf(p)){act('Face the camera',()=>{p.rot=rotTo(p.x,p.z,sh.x,sh.z);dirty();});act('Turn around',()=>{p.rot=wrapA(p.rot+Math.PI);dirty();});}
    bin('Remove '+pLabel(p),()=>removePerson(p.id));}
  else if(pr){ctx.appendChild(el('b',null,PROPDEF[pr.type].name));
    act('Turn',()=>{pr.rot+=Math.PI/4;dirty();});bin('Remove '+PROPDEF[pr.type].name,()=>{S.props=S.props.filter(x=>x!==pr);S.sel='cam';snd('tick');dirty();});}
  else{ctx.appendChild(el('b',null,'Camera '+shotId(S.cur)));
    const f=floorY(sh.x,sh.z),hh=sh.h-f,hs=HEIGHTS.filter(h=>h[1]<LOC.meta.ceil-.1),near=hs.find(h=>Math.abs(hh-h[1])<.08),ho=hs.map(h=>[String(h[1]),h[0]]);if(!near)ho.unshift(['x',hh.toFixed(1)+' m',true]);
    pick('Height',ho,near?String(near[1]):'x',v=>{sh.h=floorY(sh.x,sh.z)+parseFloat(v);relock(sh);dirty();});
    const on=sh.lock!==false&&!!personOf(sh.focus),lo=[['free','Free',on]].concat(S.people.map(q=>[q.id,pLabel(q)]));
    pick('Look at',lo,on?sh.focus:'free',v=>{const q=personOf(v);if(q){sh.focus=q.id;sh.lock=true;aimAt(sh,q);}snd('tick');dirty();});
    if(S.shots.length>1)bin('Remove this camera',()=>{S.shots.splice(S.cur,1);S.cur=clamp(S.cur,0,S.shots.length-1);clearSegs();dirty();});}
  $$('#addPop [data-add]').forEach(b=>{const k=b.dataset.add;b.disabled=k==='person'?S.people.length>=4:k==='camera'?S.shots.length>=8:S.props.length>=3;});
}
// somewhere sensible for something new: near the middle of the place, clear of what is already there
function spot(taken){const b=LOC.meta.bounds,cx=(b.x0+b.x1)/2,cz=(b.z0+b.z1)/2;
  for(let i=0;i<24;i++){const a=i*2.4,r=.6+i*.45,f=freeSpot(cx+Math.cos(a)*r,cz+Math.sin(a)*r);if(!taken.some(t=>Math.hypot(t.x-f[0],t.z-f[1])<.75))return f;}return freeSpot(cx,cz);}
function addPerson(){if(S.people.length>=4)return;const nm=S.people.filter(p=>p.who===LEAD).length,who=nm<=S.people.length-nm?LEAD:SECOND,f=spot(S.people.concat(S.props)),sh=cur();
  const id='p'+(S.n=(S.n||3)+1);S.people.push({id,who,x:f[0],z:f[1],rot:rotTo(f[0],f[1],sh.x,sh.z)});S.sel=id;snd('tick');dirty();}
function removePerson(id){const i=S.people.findIndex(p=>p.id===id);if(i<0)return;const p=S.people[i];S.people.splice(i,1);
  S.shots.forEach(sh=>{if(sh.focus===p.id){sh.focus='free';sh.focusDist=clamp(Math.hypot(p.x-sh.x,p.z-sh.z),.5,30);}});if(S.sel===p.id)S.sel='cam';snd('tick');dirty();}
function addProp(type){if(S.props.length>=3)return;const f=spot(S.people.concat(S.props)),id='o'+(S.n=(S.n||3)+1);S.props.push({id,type,x:f[0],z:f[1],rot:type==='rope'?0:-.8});S.sel=id;snd('tick');dirty();}
function addShot(){if(S.shots.length>=8){note('Eight cameras is the limit.');return;}if(take)endTake();const c=JSON.parse(JSON.stringify(cur()));c.x+=1;c.moves=[];clampCam(c);S.shots.splice(S.cur+1,0,c);S.cur++;relock(c);S.sel='cam';clearSegs();snd('tick');dirty();}
// another place: each keeps its own blocking, and the camera package comes along
function loadLoc(){const ld=$('#loading');ld.textContent='Loading the '+LOC.name.toLowerCase();ld.classList.remove('gone');if(!GL){ld.classList.add('gone');return;}
  const id=LOC.id;GL.setLocation(LOC.spec,ok=>{if(LOC.id!==id)return;ld.classList.add('gone');if(!ok)note('This place could not load here.');live.black=.9;dirty();});}
function switchLoc(id){if(id===S.loc||view.phase||!LOCS[id])return;if(take)endTake();stashSet();takeSet(id);snapLit();clearSegs();live.black=1;loadLoc();relayout(true);snd('thunk');dirty();}

/* ---------- inside the scene: look around, move, tap to focus ---------- */
const ptrs=new Map();let vdrag=null,pinch=null;
function hideHint(){$('#hint').classList.add('gone');}
function hintShow(){const h=$('#hint');h.classList.remove('gone');clearTimeout(hintShow.t);hintShow.t=setTimeout(hideHint,4600);}
function pinchDist(){const a=Array.from(ptrs.values());return Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y);}
function dolly(sh,m){const d=dirOf(sh.yaw,0),f0=floorY(sh.x,sh.z);sh.x+=d[0]*m;sh.z+=d[2]*m;sh.h+=floorY(sh.x,sh.z)-f0;clampCam(sh);}
const inScene=()=>S.mode==='scene'&&!view.phase;
vf.addEventListener('pointerdown',e=>{if(!inScene()||e.target.closest('button'))return;try{vf.setPointerCapture(e.pointerId);}catch(_){ }ptrs.set(e.pointerId,{x:e.clientX,y:e.clientY});const sh=cur();
  if(ptrs.size===1)vdrag={x:e.clientX,y:e.clientY,t:performance.now(),moved:0,yaw:sh.yaw,pitch:sh.pitch,sx:sh.x,sz:sh.z,h:sh.h,alt:e.shiftKey};else if(ptrs.size===2){pinch={d:pinchDist(),x:sh.x,z:sh.z,h:sh.h};vdrag=null;}hideHint();closePops();});
vf.addEventListener('pointermove',e=>{if(!ptrs.has(e.pointerId))return;ptrs.set(e.pointerId,{x:e.clientX,y:e.clientY});if(take||!inScene())return;const sh=cur();
  if(pinch&&ptrs.size>=2){sh.x=pinch.x;sh.z=pinch.z;sh.h=pinch.h;dolly(sh,Math.log(pinchDist()/Math.max(8,pinch.d))*2.2);dirty();return;}
  if(!vdrag)return;const dx=e.clientX-vdrag.x,dy=e.clientY-vdrag.y;vdrag.moved=Math.max(vdrag.moved,Math.hypot(dx,dy));if(vdrag.moved<5)return;
  const o=opt(sh),r=vf.getBoundingClientRect(),k=o.hfov/r.width;
  if(vdrag.alt){const rt=Math.cos(vdrag.yaw),rz=Math.sin(vdrag.yaw),m=subjDist(sh)*k;sh.x=vdrag.sx-dx*m*rt;sh.z=vdrag.sz-dx*m*rz;sh.h=vdrag.h+dy*m;clampCam(sh);}
  else{sh.yaw=vdrag.yaw-dx*k;sh.pitch=clamp(vdrag.pitch+dy*k,-1.25,1.25);sh.lock=false;}
  dirty();});
function vfUp(e){const had=ptrs.has(e.pointerId);ptrs.delete(e.pointerId);if(ptrs.size<2)pinch=null;if(!had)return;
  if(vdrag&&vdrag.moved<5&&performance.now()-vdrag.t<400&&e.type==='pointerup')tapFocus(e);vdrag=null;}
vf.addEventListener('pointerup',vfUp);vf.addEventListener('pointercancel',vfUp);
vf.addEventListener('wheel',e=>{if(!inScene()||take)return;e.preventDefault();dolly(cur(),-(e.deltaY||e.deltaX)*.004);dirty();},{passive:false});
function tapFocus(e){if(!GL||take||!inScene())return;const r=vf.getBoundingClientRect(),nx=(e.clientX-r.left)/r.width*2-1,ny=-((e.clientY-r.top)/r.height*2-1),sh=cur();
  const hit=GL.pick(nx,ny);if(hit.who){sh.focus=hit.who;}else{sh.focus='free';sh.focusDist=clamp(hit.z,.3,80);}
  const rt=$('#reticle');rt.style.left=(e.clientX-r.left)+'px';rt.style.top=(e.clientY-r.top)+'px';rt.classList.remove('go');void rt.offsetWidth;rt.classList.add('go');snd('tick');dirty();}

/* ---------- the dock and its trays ---------- */
const LOCKMSG='The package is locked. Unlock it under Look to change camera, glass, genre, era or frame shape.';
const TOOLS=[['look','Look','Start with a look. One tap sets the camera, the lens and the era.'],['lens','Lens','Turn a ring, or click a number on it. Tap the picture to focus.'],['frame','Frame','How much of the subject you see, and from where.'],['move','Move','How the camera is held and how it travels. Hover a move to preview it.'],['light','Light','What is lighting the place.']];
const SIZES=[['Wide','WS',5.2],['Full','FS',2.6],['Medium','MS',1.25],['Medium close-up','MCU',.78],['Close-up','CU',.48],['Extreme close-up','ECU',.27]];
const ANGLES=[['Front',0],['¾ left',.78],['Profile left',1.57],['Behind',3.1],['Profile right',-1.57],['¾ right',-.78]];
const MICON={push:'↑',pull:'↓',truckL:'←',truckR:'→',arcL:'↶',arcR:'↷',craneUp:'⤒',craneDn:'⤓',tiltUp:'⌃',whip:'»',rack:'◐',crash:'⊕',vertigo:'⇵'};
const MHELP={push:'Travels toward the subject.',pull:'Travels back.',truckL:'Slides left.',truckR:'Slides right.',arcL:'Circles left.',arcR:'Circles right.',craneUp:'Rises.',craneDn:'Sinks.',tiltUp:'Tips up.',whip:'Fast smeared pan.',rack:'Focus changes target.',crash:'Snap zoom in.',vertigo:'Background stretches.'};
let tool=null,lookTab='looks',promptOpen=false;
let tickT=0;
function setCap(tag,text){$('#capTag').textContent=tag;$('#capTxt').textContent=text;const t=$('#tick');t.classList.add('on');clearTimeout(tickT);tickT=setTimeout(()=>t.classList.remove('on'),3800);}
function note(t){setCap('Note',t);}
// put the camera at a distance and angle around the subject, keeping it aimed
function placeCam(sh,dist,th){const sub=subjectOf(sh),e=sub.p,d0=Math.max(.05,Math.hypot(sh.x-e[0],sh.z-e[2])),a=th==null?Math.atan2(sh.x-e[0],sh.z-e[2]):(sub.who?sub.who.rot+th:th);
  const hd=dist==null?d0:Math.sqrt(Math.max(.04,dist*dist-Math.pow(sh.h-e[1],2))),f0=floorY(sh.x,sh.z);
  sh.x=e[0]+Math.sin(a)*hd;sh.z=e[2]+Math.cos(a)*hd;sh.h+=floorY(sh.x,sh.z)-f0;clampCam(sh);if(sub.who){sh.lock=true;aimAt(sh,sub.who);}else{aimAt(sh,e);sh.focusDist=dist3(sh,e);}}
const M={
 body:id=>mutPackage(()=>{S.body=id;}),
 glass:id=>mutPackage(()=>{S.glass=id;}),
 look:L=>{mutPackage(()=>{S.body=L.body;S.glass=L.glass;S.era=L.era;});const sh=cur();sh.k=Math.max(kOf(L.t),kmin());},
 size:vh=>{const sh=cur(),o=opt(sh);placeCam(sh,vh*o.f/o.uh,null);},
 light:id=>{S.light=id;snapLit();}
};
function isSel(kind,id){const sh=cur();switch(kind){
  case'body':return S.body===id;case'glass':return S.glass===id;
  case'look':{const L=LOOKS.find(l=>l.id===id);return L.body===S.body&&L.glass===S.glass&&eraNear(S.era).y===L.era;}
  case'size':return shotSize(vhOf(sh,opt(sh)))[2]===id;
  case'genre':return S.genre===id;case'support':return sh.support===id;case'light':return S.light===id;
  case'era':return String(eraNear(S.era).y)===id;case'lock':return!!S.locked;
  case'gate':return Math.abs(parseFloat(id)-S.aspect)<.01;case'focus':return sh.focus===id;
  case'height':return Math.abs(sh.h-floorY(sh.x,sh.z)-parseFloat(id))<.08;
  case'angle':{const s=subjectOf(sh);return!!s.who&&Math.abs(wrapA(aroundOf(sh,s.who)-parseFloat(id)))<.2;}}return false;}
// live thumbnails: every card shows this shot through that option
const thumbAspect=()=>clamp(S.aspect,1,2.39);
let thumbT=0;
function queueThumbs(){clearTimeout(thumbT);thumbT=setTimeout(drawThumbs,260);}
function blit(c){const g=$('#gl'),x=c.getContext('2d'),ta=c.width/c.height,ga=g.width/g.height;let sw=g.width,sh2=g.height,sx0=0,sy0=0;if(ga>ta){sw=g.height*ta;sx0=(g.width-sw)/2;}else{sh2=g.width/ta;sy0=(g.height-sh2)/2;}x.drawImage(g,sx0,sy0,sw,sh2,0,0,c.width,c.height);}
const THUMB={body:id=>M.body(id),glass:id=>M.glass(id),look:id=>M.look(LOOKS.find(l=>l.id===id)),size:id=>M.size(SIZES.find(z=>z[1]===id)[2]),light:id=>M.light(id)};
function drawThumbs(){
  if(!GL||!GL.W||!GL.ready||!tool||!inScene())return;if(take||vdrag||rings.some(r=>r.down)||view.fx<1){queueThumbs();return;}
  const cards=$$('#pbody .card[data-th]');if(!cards.length)return;
  const saved=JSON.stringify(S),f0=F.cur,v0=F.vel,b0=live.black,l0=Object.assign({},lit);live.black=0;
  try{cards.forEach(c=>{S=JSON.parse(saved);const fn=THUMB[c.dataset.kind];if(!fn)return;fn(c.dataset.id);renderStill();blit($('canvas',c));});}
  catch(e){if(window.console)console.warn(e);}
  finally{S=JSON.parse(saved);Object.assign(lit,l0);renderStill();F.cur=f0;F.vel=v0;live.black=b0;}
}
function card(kind,id,title,sub,desc,thumb,fn){const b=el('button','card');b.type='button';b.dataset.kind=kind;b.dataset.id=String(id);b.setAttribute('role','radio');b.setAttribute('aria-checked','false');
  if(thumb&&GL){b.dataset.th='1';const c=document.createElement('canvas');c.width=344;c.height=Math.round(344/thumbAspect());b.appendChild(c);}
  b.appendChild(el('span','ct',title));if(sub)b.appendChild(el('span','cs',sub));if(desc)b.appendChild(el('span','cd',desc));b.addEventListener('click',fn);return b;}
function chipBtn(kind,id,label,fn){const b=el('button','chip',label);b.type='button';b.dataset.kind=kind;b.dataset.id=String(id);b.setAttribute('aria-pressed','false');b.addEventListener('click',fn);return b;}
function grp(title,wrap){const g=el('div','grp');g.appendChild(el('h3',null,title));g.row=el('div','row'+(wrap?' wrap':''));g.appendChild(g.row);return g;}
const packChange=fn=>{if(setPackage(fn)){live.black=1;snd('thunk');}};
const TRAY={
 look(s){
  if(lookTab==='looks')LOOKS.forEach(L=>s.appendChild(card('look',L.id,L.name,null,L.desc,true,()=>{if(S.locked){note(LOCKMSG);return;}M.look(L);live.black=1;snd('thunk');dirty();})));
  else if(lookTab==='camera')BODIES.forEach(x=>s.appendChild(card('body',x.id,x.plain,x.name,x.blurb,true,()=>{if(S.body!==x.id)packChange(()=>{S.body=x.id;});})));
  else if(lookTab==='glass')GLASS.forEach(x=>s.appendChild(card('glass',x.id,x.plain,x.name,x.blurb,true,()=>{if(S.glass!==x.id)packChange(()=>{S.glass=x.id;});})));
  else{const e=grp('Era');ERAS.forEach(r=>e.row.appendChild(chipBtn('era',r.y,"'"+String(r.y).slice(2),()=>{if(setPackage(()=>{S.era=r.y;}))snd('tick');})));s.appendChild(e);
    const g=grp('Frame shape');ASPECTS.forEach(a=>g.row.appendChild(chipBtn('gate',a[0],a[1],()=>{if(setPackage(()=>{S.aspect=a[0];}))relayout(true);})));s.appendChild(g);
    const l=grp('Keep it the same in every shot');l.row.appendChild(chipBtn('lock','1','Lock the package',()=>{S.locked=!S.locked;snd('thunk');dirty();}));s.appendChild(l);}
 },
 frame(s){
  SIZES.forEach(z=>s.appendChild(card('size',z[1],z[0],null,null,true,()=>{if(take)endTake();M.size(z[2]);snd('tick');dirty();})));
  const a=grp('Angle');ANGLES.forEach(v=>a.row.appendChild(chipBtn('angle',v[1],v[0],()=>{if(take)endTake();const sh=cur();placeCam(sh,subjDist(sh),v[1]);dirty();})));s.appendChild(a);
  const h=grp('Lens height');HEIGHTS.filter(v=>v[1]<LOC.meta.ceil-.1).forEach(v=>h.row.appendChild(chipBtn('height',v[1],v[0],()=>{if(take)endTake();const sh=cur();sh.h=floorY(sh.x,sh.z)+v[1];relock(sh);dirty();})));s.appendChild(h);
 },
 move(s){
  const o=grp('Held');[['shoulder','Shoulder'],['sticks','Tripod']].forEach(v=>o.row.appendChild(chipBtn('support',v[0],v[1],()=>{cur().support=v[0];snd('tick');dirty();})));s.appendChild(o);
  const m=grp('Add a move',true);MOVE_ORDER.forEach(id=>{const bt=el('button','mv');bt.type='button';bt.dataset.mv=id;bt.title=MHELP[id];bt.appendChild(el('span','mi',MICON[id]));bt.appendChild(el('span','mt',MV[id].label));
    bt.addEventListener('click',()=>addMove(id));bt.addEventListener('mouseenter',()=>{if(!take&&inScene())rollWith([id],true);});bt.addEventListener('mouseleave',()=>{if(take&&take.preview)endTake();});m.row.appendChild(bt);});
  s.appendChild(m);
  const st=grp('This shot');st.row.id='stack';s.appendChild(st);
  const f=grp('Feel',true);Object.keys(GENRES).forEach(id=>f.row.appendChild(chipBtn('genre',id,GENRES[id].label,()=>{setPackage(()=>{S.genre=id;});})));f.row.style.maxWidth='260px';s.appendChild(f);
 },
 light(s){Object.keys(LOC.lights).forEach(id=>s.appendChild(card('light',id,LOC.lights[id].label,null,LOC.lights[id].desc,true,()=>{S.light=id;snd('thunk');dirty();})));},
 lens(){}
};
function buildTray(){const tr=$('#tray');tr.classList.toggle('open',!!tool);if(!tool)return;
  const body=$('#pbody'),lens=$('#lensPane'),tabs=$('#trayTabs');$('#trayHint').textContent=TOOLS.find(t=>t[0]===tool)[2];
  tabs.textContent='';body.textContent='';lens.hidden=tool!=='lens';body.hidden=tool==='lens';
  if(tool==='look')[['looks','Looks'],['camera','Camera'],['glass','Glass'],['more','Era and frame']].forEach(t=>{const b=el('button',null,t[1]);b.type='button';b.setAttribute('role','tab');b.setAttribute('aria-selected',String(lookTab===t[0]));b.addEventListener('click',()=>{lookTab=t[0];buildTray();uiDirty=true;});tabs.appendChild(b);});
  const s=el('div','strip');body.appendChild(s);TRAY[tool](s);
  if(tool==='lens')requestAnimationFrame(()=>rings.forEach(r=>r.size()));}
function setTool(id){tool=tool===id?null:id;if(take&&take.preview)endTake();if(tool)setPrompt(false);closePops();buildTray();uiDirty=true;}
function syncTray(){
  const ind=$('#toolInd'),on=tool&&$('#tools [data-tool="'+tool+'"]');
  $$('#tools .tool').forEach(b=>b.setAttribute('aria-expanded',String(b.dataset.tool===tool)));
  if(on){ind.style.width=on.offsetWidth+'px';ind.style.transform='translateX('+on.offsetLeft+'px)';ind.style.opacity='1';}else ind.style.opacity='0';
  if(!tool)return;const sh=cur(),g=glassOf(S.glass);
  if(tool==='lens'){const fr=$('#focusRow');fr.textContent='';S.people.forEach(p=>fr.appendChild(chipBtn('focus',p.id,pLabel(p),()=>{cur().focus=p.id;snd('tick');dirty();})));
    if(!S.people.length)fr.appendChild(el('span','empty','Tap the picture.'));
    const a=$('#amp');if(document.activeElement!==a)a.value=S.amp;$('#ampOut').textContent=S.amp<=1.02?'true optics':'× '+S.amp.toFixed(2);}
  if(tool==='move'){const st=$('#stack');if(st){st.textContent='';if(!sh.moves.length)st.appendChild(el('span','empty','No move yet.'));
      sh.moves.forEach((id,i)=>{const c=el('button','chip st');c.type='button';c.appendChild(el('b',null,String(i+1)));c.appendChild(document.createTextNode(MV[id].label+'  ×'));c.setAttribute('aria-label','Remove '+MV[id].label);c.addEventListener('click',()=>{cur().moves.splice(i,1);dirty();});st.appendChild(c);});
      const rb=el('button','pill go sm',take&&!take.preview?'Cut':'Roll');rb.type='button';rb.id='rollBtn';rb.addEventListener('click',roll);st.appendChild(rb);}
    $$('#pbody .mv').forEach(b=>{const need=!!MV[b.dataset.mv].zoom&&!g.zoom;b.classList.toggle('needs',need);b.title=MHELP[b.dataset.mv]+(need?' Needs the zoom lens; clicking mounts it.':'');});}
  $$('#pbody .card[data-kind]').forEach(c=>c.setAttribute('aria-checked',String(isSel(c.dataset.kind,c.dataset.id))));
  $$('#tray .chip[data-kind]').forEach(c=>{c.setAttribute('aria-pressed',String(isSel(c.dataset.kind,c.dataset.id)));if(c.dataset.kind==='lock')c.textContent=S.locked?'Locked. Tap to unlock':'Lock the package';});
  queueThumbs();}
function addMove(id){const sh=cur(),g=glassOf(S.glass);if(take)endTake();
  if(MV[id].zoom&&!g.zoom){if(S.locked){note(MV[id].label+' needs a zoom lens, and the package is locked on '+g.plain.toLowerCase()+'.');return;}setPackage(()=>{S.glass='optimo';});live.black=1;snd('thunk');note('Mounted the zoom lens: '+MV[id].label.toLowerCase()+' needs one.');}
  if(sh.moves.length>=4){note('Four moves is the limit for one shot. Remove one first.');return;}
  cur().moves.push(id);snd('tick');dirty();}
// menus and the prompt drawer
function closePops(){['addPop','menu','locPop'].forEach(id=>{$('#'+id).hidden=true;});['addBtn','menuBtn','locBtn'].forEach(id=>$('#'+id).setAttribute('aria-expanded','false'));}
function togglePop(pop,btn){const p=$('#'+pop),was=!p.hidden;closePops();if(!was){p.hidden=false;$('#'+btn).setAttribute('aria-expanded','true');}}
function setPrompt(o){promptOpen=o==null?!promptOpen:!!o;const d=$('#prompt');d.classList.toggle('open',promptOpen);d.inert=!promptOpen;$('#promptBtn').setAttribute('aria-expanded',String(promptOpen));if(promptOpen){closePops();if(tool&&viewEl.clientWidth<700)setTool(null);}}

/* ---------- the written prompt ---------- */
const segEls=new Map();
const CAP_ORDER=['place','light','glass','body','iris','focus','move','genre','era','frame','gate'];
function flash(e){e.classList.add('lit');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('lit'),140);}
function renderLayer(){const segs=buildSegs(cur()),bx=$('#segs'),keys=segs.map(s=>s.k),changed=[];
  segEls.forEach((e,k)=>{if(keys.indexOf(k)<0){e.remove();segEls.delete(k);}});
  let prev=null,words=0;
  segs.forEach(s=>{words+=s.text.split(/\s+/).length;if(s.k==='scene')return;let e=segEls.get(s.k);if(!e){e=el('p','seg');e.appendChild(el('span','tag',s.tag));e.appendChild(el('span','txt',''));segEls.set(s.k,e);}
    const t=e.lastChild;if(t.textContent!==s.text){const first=t.textContent==='';t.textContent=s.text;if(!first){flash(e);changed.push(s.k);}}
    const want=prev?prev.nextSibling:bx.firstChild;if(want!==e)bx.insertBefore(e,want);prev=e;});
  if(changed.length&&!promptOpen){const k=CAP_ORDER.find(c=>changed.indexOf(c)>=0)||changed[0],s=segs.find(x=>x.k===k);setCap(s.tag,s.text);}
  $('#count').textContent=words+' words · shot '+shotId(S.cur);}
function clearSegs(){segEls.forEach(e=>{e.lastChild.textContent='';});}
function renderShots(){const host=$('#shotTabs');host.textContent='';
  S.shots.forEach((sh,i)=>{const b=el('button','tab',shotId(i));b.type='button';b.setAttribute('aria-current',String(i===S.cur));b.setAttribute('aria-label','Shot '+shotId(i));
    b.addEventListener('click',()=>{if(i===S.cur)return;if(take)endTake();S.cur=i;S.sel='cam';live.black=.8;clearSegs();snd('tick');dirty();});host.appendChild(b);});
  if(S.shots.length<8){const p=el('button','tab plus','+');p.type='button';p.setAttribute('aria-label','Add a shot');p.addEventListener('click',addShot);host.appendChild(p);}}
function focusLabel(sh){const p=personOf(sh.focus);return p?pLabel(p):fmtM(sh.focusDist);}
function renderReport(){const b=bodyOf(S.body),g=glassOf(S.glass),f=$('#repFields');f.textContent='';
  [['Production',S.name],['Location',LOC.name],['Camera',b.name],['Format',b.fmt],['Glass',g.name],['Era',eraNear(S.era).y+'s'],['Genre',GENRES[S.genre].label],['Gate',aspectLabel(S.aspect)]].forEach(p=>{const d=el('div','fld');d.appendChild(el('span',null,p[0]));d.appendChild(el('b',null,p[1]));f.appendChild(d);});
  const rows=$('#repRows');rows.textContent='';
  S.shots.forEach((sh,i)=>{const o=opt(sh),sz=shotSize(vhOf(sh,o)),tr=el('tr',i===S.cur?'cur':'');
    [shotId(i),fmtF(sh.focal)+'mm','T'+fmtT(sh.k,g),focusLabel(sh),(sh.h-floorY(sh.x,sh.z)).toFixed(2)+' m',sz[2],(sh.support==='shoulder'?'HH':'sticks')+(sh.moves.length?', '+sh.moves.map(m=>MV[m].label.toLowerCase()).join(' > '):'')].forEach(v=>tr.appendChild(el('td',null,v)));rows.appendChild(tr);});}
let locKey='';
function renderLocs(){$('#locName').textContent=LOC.name;if(locKey===S.loc)return;locKey=S.loc;const host=$('#locPop');host.textContent='';
  Object.keys(LOCS).forEach(id=>{const l=LOCS[id],b=el('button','place');b.type='button';b.dataset.loc=id;b.setAttribute('role','menuitemradio');b.setAttribute('aria-checked',String(id===S.loc));
    const im=new Image();im.alt='';im.decoding='async';im.onerror=()=>{im.remove();};im.src='loc-'+id+'.jpg';b.appendChild(im);b.appendChild(el('b',null,l.name));b.appendChild(el('span',null,l.blurb));
    b.addEventListener('click',()=>{closePops();switchLoc(id);});host.appendChild(b);});}
function syncUI(){
  const sh=cur(),o=opt(sh),g=o.g,sz=shotSize(vhOf(sh,o));
  if(S.sel!=='cam'&&!selEnt())S.sel='cam';
  if(sh.focus!=='free'&&!personOf(sh.focus))sh.focus='free';
  if(GL)GL.sync(S.people.map(p=>({id:p.id,who:p.who,pose:p.pose,x:p.x,y:floorY(p.x,p.z),z:p.z,rot:p.rot})),S.props.map(p=>({id:p.id,type:p.type,x:p.x,y:floorY(p.x,p.z),z:p.z,rot:p.rot})),CAST);
  $('#nameplate').textContent=g.plain+' · '+g.name+(g.sq>1?' · 2× anamorphic':'');
  if(!irisRing.busy())irisRing.set((sh.k-kmin())*IRIS_STEP);
  if(!focalRing.busy())focalRing.set(focalAngle(sh));
  rings.forEach(r=>{r.dirty=true;});
  const T='T'+fmtT(sh.k,g);
  $('#rvIris').textContent=T;$('#rvFocal').textContent=fmtF(sh.focal)+' mm';$('#rlFocal').textContent=g.zoom?'Zoom':'Focal';
  $('#ringIris').setAttribute('aria-valuetext',T);$('#ringFocal').setAttribute('aria-valuetext',fmtF(sh.focal)+' millimetres');
  $('#ovFocal').textContent=fmtF(sh.focal);$('#ovT').textContent=T;$('#ovSize').textContent=sz[2];$('#ovShot').textContent=shotId(S.cur);
  const ta=$('#scene');if(document.activeElement!==ta&&ta.value!==sh.scene)ta.value=sh.scene;
  const pn=$('#projName');if(document.activeElement!==pn)pn.value=S.name;
  $('#sndBtn').setAttribute('aria-pressed',String(S.sound));$('#sndState').textContent=S.sound?'On':'Off';
  setModeClasses();layoutStage();renderLayer();renderShots();renderLocs();if(!$('#reportModal').hidden)renderReport();syncTray();uiDirty=false;
}
async function copyText(t,btn){const done=()=>{const o=btn.dataset.l||btn.textContent;btn.dataset.l=o;btn.textContent='Copied';setTimeout(()=>{btn.textContent=o;},1300);};
  try{await navigator.clipboard.writeText(t);done();}catch(e){const ta=$('#copyOut');ta.hidden=false;ta.value=t;setPrompt(true);ta.focus();ta.select();try{if(document.execCommand('copy'))done();}catch(_){ }}}
function allShotsText(){return S.shots.map((sh,i)=>'SHOT '+shotId(i)+'\n'+plainPrompt(sh)).join('\n\n\n');}
const r2=v=>+v.toFixed(2);
function settingsJson(){const b=bodyOf(S.body),g=glassOf(S.glass);return JSON.stringify({project:S.name,location:LOC.name,light:LOC.lights[S.light].label,note:'x is metres to the right and z is metres toward the viewer, on the floor plan as the stage first shows it',
  package:{body:b.name,format:b.fmt,glass:g.name,era:eraNear(S.era).y+'s',genre:GENRES[S.genre].label,gate:aspectLabel(S.aspect),locked:S.locked},
  people:S.people.map(p=>({who:pLabel(p),x:r2(p.x),z:r2(p.z),facing_deg:Math.round(p.rot*57.3),where:zoneOf(p.x,p.z)})),props:S.props.map(p=>({what:PROPDEF[p.type].name,x:r2(p.x),z:r2(p.z)})),
  shots:S.shots.map((sh,i)=>({shot:shotId(i),focal_mm:sh.focal,t_stop:fmtT(sh.k,g),camera:{x:r2(sh.x),z:r2(sh.z),lens_height_m:r2(sh.h-floorY(sh.x,sh.z)),pan_deg:Math.round(sh.yaw*57.3),tilt_deg:Math.round(sh.pitch*57.3)},focus:focusLabel(sh),operator:sh.support,moves:sh.moves.map(m=>MV[m].label),scene:sh.scene,prompt:plainPrompt(sh)}))},null,2);}
function build(){
  TOOLS.forEach(t=>{const b=el('button','tool',t[1]);b.type='button';b.dataset.tool=t[0];b.title=t[2];b.setAttribute('aria-expanded','false');b.setAttribute('aria-controls','tray');b.addEventListener('click',()=>setTool(t[0]));$('#tools').appendChild(b);});
}
function wire(){
  $('#projName').addEventListener('input',e=>{S.name=e.target.value;dirty();});
  $('#sndBtn').addEventListener('click',()=>{S.sound=!S.sound;dirty();if(S.sound)snd('tick');});
  $('#resetBtn').addEventListener('click',()=>{if(take)endTake();closePops();const m=S.mode,was=S.loc;S=DEFAULT();S.mode=m;LOC=LOCS[S.loc];snapLit();clearSegs();if(was!==S.loc)loadLoc();relayout(true);live.black=m==='scene'?1:0;dirty();});
  $('#enterBtn').addEventListener('click',enterScene);$('#toStage').addEventListener('click',leaveScene);
  $('#addBtn').addEventListener('click',()=>togglePop('addPop','addBtn'));$('#menuBtn').addEventListener('click',()=>togglePop('menu','menuBtn'));$('#locBtn').addEventListener('click',()=>togglePop('locPop','locBtn'));
  $$('#addPop [data-add]').forEach(b=>b.addEventListener('click',()=>{const k=b.dataset.add;closePops();if(k==='person')addPerson();else if(k==='camera')addShot();else addProp(k);}));
  {const w=$('#addPop [data-add="person"] span');if(w)w.textContent=(LEAD===SECOND?CAST[LEAD].label:CAST[LEAD].label+' or '+CAST[SECOND].label)+', standing';}
  $('#promptBtn').addEventListener('click',()=>setPrompt());$('#promptClose').addEventListener('click',()=>setPrompt(false));$('#tick').addEventListener('click',()=>setPrompt(true));
  $('#copyBtn').addEventListener('click',e=>copyText(plainPrompt(cur()),e.currentTarget));
  $('#copyAll').addEventListener('click',e=>copyText(allShotsText(),e.currentTarget));
  $('#copyJson').addEventListener('click',e=>copyText(settingsJson(),$('b',e.currentTarget)));
  $('#copyShot').addEventListener('click',e=>copyText(plainPrompt(cur()),e.currentTarget));
  $('#reportBtn').addEventListener('click',()=>{closePops();renderReport();$('#reportModal').hidden=false;});
  $('#repClose').addEventListener('click',()=>{$('#reportModal').hidden=true;});$('#reportModal').addEventListener('click',e=>{if(e.target===e.currentTarget)e.currentTarget.hidden=true;});
  $('#scene').addEventListener('input',e=>{cur().scene=e.target.value;dirty();});
  $('#amp').addEventListener('input',e=>{S.amp=parseFloat(e.target.value);dirty();});
  document.addEventListener('pointerdown',e=>{if(!e.target.closest('.pop')&&!e.target.closest('#addBtn,#menuBtn,#locBtn'))closePops();});
  window.addEventListener('keydown',e=>{const typing=/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
    if(e.key===' '&&document.activeElement===document.body){e.preventDefault();roll();}
    else if(e.key==='Escape'){if(!$('#reportModal').hidden)$('#reportModal').hidden=true;else if(!$('#addPop').hidden||!$('#menu').hidden||!$('#locPop').hidden)closePops();else if(promptOpen)setPrompt(false);else if(tool)setTool(null);else if(!typing)leaveScene();}
    else if(e.key==='Enter'&&document.activeElement===document.body&&S.mode==='stage')enterScene();});
  window.addEventListener('resize',()=>{relayout();rings.forEach(r=>r.size());});
  if(window.ResizeObserver)new ResizeObserver(()=>{if(view.phase)return;if(Math.abs(viewEl.clientWidth-box.sw)>1||Math.abs(viewEl.clientHeight-box.sh)>1)relayout();}).observe(viewEl);
  if(window.IntersectionObserver)new IntersectionObserver(es=>{vfVisible=es[0].isIntersecting;}).observe(vf);
}
// ask Claude to develop the scene line, where the viewer allows it
(async function(){try{if(!(window.claude&&window.claude.use))return;const sample=await window.claude.use('sample');if(!sample)return;const btn=$('#devBtn'),ta=$('#scene'),noteEl=$('#sceneNote');btn.hidden=false;
  btn.addEventListener('click',async()=>{const idea=ta.value.trim();if(!idea)return;const keep=cur().scene;btn.disabled=true;btn.textContent='Writing…';noteEl.textContent='Claude is writing the moment.';
    const ask='Rewrite the idea below as one or two sentences describing what happens in a single film shot: the subject and their action only. Rules: a believable interrupted moment, not a pose. Give the person one real physical task. Name each light source that exists in the scene. No camera, lens, framing or style words. No dialogue. Under 45 words. Plain language. Return only the sentences.\n\nIdea: '+idea;
    try{const res=await sample(ask,{modelTier:'quick',cache:false,onText:({text})=>{ta.value=text;}});const out=String(res&&res.text||'').trim();if(out){ta.value=out;cur().scene=out;noteEl.textContent='Developed by Claude. Edit it freely.';dirty();}else{ta.value=keep;}}
    catch(err){ta.value=keep;const c=err&&err.code;if(c==='not_granted'){btn.hidden=true;noteEl.textContent='Your words. The rig writes the rest.';}else noteEl.textContent=c==='rate_limited'?'Claude is busy. Try again in a moment.':'Could not reach Claude. Your text is unchanged.';}
    finally{btn.disabled=false;btn.textContent='Develop with Claude';}});}catch(e){}})();

/* ---------- frame loop ---------- */
const ZERO={yaw:0,pitch:0,roll:0,bob:0};
const NEUTRAL={K:0,CA:0,vig:.12,hal:0,veil:0,grain:.006,bleach:0,slope:[1,1,1],offset:[0,0,0],power:[1,1,1],tint:[1,1,1]};
const LITK=['a','b','la','lb','t0','t1','t2','s0','s1','s2'];
const litOf=()=>{const L=LOC.lights[S.light]||LOC.lights[LOC.light0];return{a:L.a,b:L.b,la:L.lamp[0],lb:L.lamp[1],t0:L.tint[0],t1:L.tint[1],t2:L.tint[2],s0:L.sky[0],s1:L.sky[1],s2:L.sky[2]};};
const lit=litOf();
function snapLit(){Object.assign(lit,litOf());}
let last=0,clock=0,slow=0,frames=0;
function lensParams(sh,o,H){
  const g=o.g,b=o.b,e=eraAt(S.era),amp=S.amp,stops=sh.k-kOf(g.tmin),open=1-clamp(stops/2.5,0,1);
  const fm=1/F.cur,s=Math.max(fm*1000,o.f*1.5),uA=.5*(o.f*o.f/(o.N*(s-o.f)))/o.uh*H*ampBlur();
  let dist=g.dist;if(g.zoom){const t=Math.log(o.f/g.zoom[0])/Math.log(g.zoom[1]/g.zoom[0]);dist=lerp(.07,-.025,clamp(t*1.6,0,1));}
  const gs=Math.max(0,sh.k-1),maxCoc=.045*H,wv=b.weave+e.weave,wt=Math.floor(clock*24);
  return{focus:fm,uA,aniso:1/g.sq,maxCoc,maxSprite:.2*H,edge:g.edge*amp*.009*H,rs:maxCoc*maxCoc/(2*(quality<.8?70:110)),
    K:dist*amp,Kx:g.sq>1?1.9:1,CA:g.ca*amp,vig:g.vig*amp*(.75+.6*open),
    bloom:(.45*g.bloom+g.glow*open)*lerp(1,amp,.6)*e.bloomMul,hal:b.hal+e.hal,streak:g.streak*amp,st:g.st,veil:g.veil*amp+e.veil,
    grain:(b.grain*e.grainMul+e.grainAdd)*(1+gs*.16)+(b.film?0:gs*.004),gsize:Math.max(.8,b.gsize*H/620),soft:(.45+g.soft+b.soft)*H/620,
    sat:e.sat,bleach:e.bleach,slope:e.slope,offset:e.offset,power:e.power,tint:[1+g.warm,1,1-g.warm],
    weave:reduceMotion?[0,0]:[Math.sin(wt*12.9898)*wv,Math.sin(wt*78.233)*wv],flick:reduceMotion?0:Math.sin(wt*3.7)*wv*18,
    blades:g.blades,poly:g.poly*clamp(stops/1.2,0,1),ring:g.ring*amp,loca:g.loca*amp,cat:g.cat*Math.min(amp,1.7)*(.35+.65*open),
    pxPerUnit:H/(2*Math.tan(o.vfov/2)),exp:1,black:live.black,motion:live.mb,time:clock};
}
// the lens settings, eased in as the camera comes down from the bird's-eye view
function frameParams(sh,o,dt){const Hb=GL.H*box.gh/Math.max(cv.h,1),P=lensParams(sh,o,Hb),b=view.b,fx=view.fx,N=NEUTRAL;
  P.uA*=smooth(.5,1,b);P.streak*=fx;P.edge*=fx;P.weave=[P.weave[0]*fx,P.weave[1]*fx];P.flick*=fx;P.motion*=fx;
  ['K','CA','vig','hal','veil','grain','bleach'].forEach(k=>{P[k]=lerp(N[k],P[k],fx);});P.bloom=lerp(.32,P.bloom,fx);P.sat=lerp(1,P.sat,fx);P.soft=lerp(.4*Hb/620,P.soft,fx);
  ['slope','offset','power','tint'].forEach(k=>{P[k]=P[k].map((v,i)=>lerp(N[k][i],v,fx));});
  P.a=lit.a*LOC.gain.a;P.b=lit.b*LOC.gain.b;P.tint2=[lit.t0,lit.t1,lit.t2];P.lamp=[lit.la,lit.lb];P.sky=[lit.s0,lit.s1,lit.s2];P.fogc=LOC.fogc;
  P.exp=lerp(LOC.stageExp,1,b);P.cards=smooth(.3,.75,b);P.dt=dt;P.still=reduceMotion;return P;}
function paint(pose,o){if(!GL||!GL.W)return;const vL=2*Math.atan(Math.tan(o.vfov/2)*Math.max(cv.h,1)/Math.max(box.gh,1)),b=view.b,er=smooth(.18,1,b);
  TQ.e.set(pose.pitch,-pose.yaw,pose.roll||0,'YXZ');TQ.q.setFromEuler(TQ.e);TQ.qo.copy(TQ.qb).slerp(TQ.q,er);
  GL.setCam([lerp(stg.w0[0],pose.pos[0],b),lerp(stg.Hc,pose.pos[1],b),lerp(stg.w0[1],pose.pos[2],b)],[TQ.qo.x,TQ.qo.y,TQ.qo.z,TQ.qo.w],2*Math.atan(lerp(Math.tan(BIRD_FOV/2),Math.tan(vL/2),b)));}
function poseFor(sh,st,nz){const p=poseOf(st);return{pos:[p.pos[0],p.pos[1]+nz.bob,p.pos[2]],yaw:p.yaw+nz.yaw,pitch:p.pitch+nz.pitch,roll:nz.roll};}
function goalOf(sh,st,pose){let tgt=null;
  if(st.focusT==='B'){const t=rackTarget(sh);if(!t)return 1/14;tgt=eyeOf(t);}
  else{const p=personOf(sh.focus);if(!p)return 1/clamp(sh.focusDist,.3,1e4);tgt=eyeOf(p);}
  const d=dirOf(pose.yaw,pose.pitch);return 1/Math.max(.3,(tgt[0]-pose.pos[0])*d[0]+(tgt[1]-pose.pos[1])*d[1]+(tgt[2]-pose.pos[2])*d[2]);}
function renderStill(){if(!GL||!GL.W)return;const sh=cur(),st=baseSt(sh),o=opt(sh),pose=poseFor(sh,st,ZERO);paint(pose,o);F.cur=clamp(goalOf(sh,st,pose),1e-4,1/DNEAR);GL.render(frameParams(sh,o,0));}
function frame(now){
  requestAnimationFrame(frame);
  const real=Math.max(0,(now-last)/1000)||0,dt=Math.min(.05,real);last=now;clock+=dt;
  stepView(Math.min(.3,real));
  if(take)stepTake(dt);
  const sh=cur(),st=take?take.st:baseSt(sh),o=opt(sh,st.fmul);
  let nz=ZERO;
  if(sh.support==='shoulder'&&!reduceMotion&&S.mode==='scene'){const E=GENRES[S.genre].energy,t=clock,k=.0042*E,tw=6.2832;nz={
    yaw:k*(Math.sin(tw*.31*t+1)*.55+Math.sin(tw*.83*t+2.2)*.3+Math.sin(tw*2.3*t)*.1+Math.sin(tw*4.1*t+.7)*.05),
    pitch:k*.85*(Math.sin(tw*.27*t+.3)*.5+Math.sin(tw*.71*t+4)*.32+Math.sin(tw*2.7*t+1)*.12+Math.sin(tw*3.7*t)*.06),
    roll:.0032*E*(Math.sin(tw*.23*t+.5)*.6+Math.sin(tw*.67*t+1.9)*.4),bob:.004*E*Math.sin(tw*.9*t)};}
  const pose=poseFor(sh,st,nz);
  if(take&&live.last!=null&&!reduceMotion)live.mb=clamp(-(pose.yaw-live.last)/o.hfov*.5,-.12,.12);else live.mb=0;
  live.last=take?pose.yaw:null;
  const goal=goalOf(sh,st,pose);
  if(!focusRing.down){if(reduceMotion){F.cur=goal;F.vel=0;}else{F.vel+=(140*(goal-F.cur)-14*F.vel)*dt;F.cur+=F.vel*dt;}F.cur=clamp(F.cur,1e-4,1/DNEAR);
    if(Math.abs(focusRing.vel)<.02&&focusRing.goal==null)focusRing.set(aOfD(1/F.cur));}
  live.black*=Math.exp(-dt*9);if(live.black<.004)live.black=0;
  const tg=litOf(),kk=reduceMotion?1:1-Math.exp(-dt*3.5);LITK.forEach(k=>{lit[k]+=(tg[k]-lit[k])*kk;});
  if(uiDirty)syncUI();
  if(GL&&vfVisible&&GL.W){paint(pose,o);GL.render(frameParams(sh,o,dt));
    if(dt>.034)slow++;if(++frames>=90){if(slow>55&&quality>.62&&!view.phase){quality-=.18;fitGL();}slow=0;frames=0;}}
  if(tool==='lens'){rings.forEach(r=>{r.tick(dt);if(r.dirty)r.draw();});}
  if(S.mode==='scene'){const fd=1/F.cur,ftxt=fd>150?'∞':fd<10?fd.toFixed(2):fd.toFixed(1),fo=$('#ovFocus');
    if(fo.textContent!==ftxt){fo.textContent=ftxt;$('#rvFocus').textContent=fd>150?'∞':ftxt+' m · '+(fd*3.2808).toFixed(1)+' ft';}}
}

build();wire();
measure();cardBox('stage');canvasBox('stage');drawStageStatic();setModeClasses();
F.cur=1/Math.max(.5,subjDist(cur()));
syncUI();fitGL();loadLoc();
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(()=>{rings.forEach(r=>{r.size();});});
$('#repDate').textContent=new Date().toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}).toUpperCase();
requestAnimationFrame(frame);
})();
</script>
