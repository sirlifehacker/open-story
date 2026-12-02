/* ---------- rings ---------- */
const HALF=1.32;
class Ring{
  constructor(el,cfg){this.el=el;this.cfg=cfg;this.x=el.getContext('2d');this.ang=0;this.vel=0;this.goal=null;this.down=null;this.det=-1;this.dirty=true;this.w=0;
    el.addEventListener('pointerdown',e=>{try{el.setPointerCapture(e.pointerId);}catch(_){ }this.down={x:e.clientX,a:this.ang,lx:e.clientX,lt:performance.now(),m:0};this.vel=0;this.goal=null;hideHint();e.preventDefault();el.focus({preventScroll:true});});
    el.addEventListener('pointermove',e=>{if(!this.down)return;const now=performance.now(),dtm=Math.max(1,now-this.down.lt);this.vel=-(e.clientX-this.down.lx)/this.R/(dtm/1000);this.down.lx=e.clientX;this.down.lt=now;this.down.m=Math.max(this.down.m,Math.abs(e.clientX-this.down.x));this.user(this.down.a-(e.clientX-this.down.x)/this.R);});
    const up=e=>{if(!this.down)return;const dn=this.down;this.down=null;if(dn.m<4&&e&&e.type==='pointerup'){const r=this.el.getBoundingClientRect(),th=Math.asin(clamp((e.clientX-r.left-this.w/2)/this.R,-1,1)),a=clamp(this.ang+th,this.cfg.range()[0],this.cfg.range()[1]);this.vel=0;this.goal=this.dets()?this.nearest(a):a;return;}if(this.dets()){this.vel=0;this.goal=this.nearest(this.ang);}};
    el.addEventListener('pointerup',up);el.addEventListener('pointercancel',up);
    el.addEventListener('wheel',e=>{e.preventDefault();this.goal=null;this.vel=0;this.user(this.ang+(Math.abs(e.deltaY)>Math.abs(e.deltaX)?e.deltaY:e.deltaX)*.0016);clearTimeout(this.wt);if(this.dets())this.wt=setTimeout(()=>{this.goal=this.nearest(this.ang);},170);},{passive:false});
    el.addEventListener('keydown',e=>{const dir=(e.key==='ArrowRight'||e.key==='ArrowUp')?1:(e.key==='ArrowLeft'||e.key==='ArrowDown')?-1:0;if(!dir)return;e.preventDefault();const d=this.dets();if(d){this.goal=null;this.user(d[clamp(this.nearestIdx(this.ang)+dir,0,d.length-1)]);}else this.user(this.ang+dir*.035);});
  }
  dets(){return this.cfg.detents?this.cfg.detents():null;}
  nearestIdx(a){const d=this.dets();let bi=0,bd=1e9;for(let i=0;i<d.length;i++){const dd=Math.abs(d[i]-a);if(dd<bd){bd=dd;bi=i;}}return bi;}
  nearest(a){return this.dets()[this.nearestIdx(a)];}
  user(a){const r=this.cfg.range();a=clamp(a,r[0],r[1]);if(a===this.ang)return;this.ang=a;this.dirty=true;if(this.dets()){const i=this.nearestIdx(a);if(i!==this.det){this.det=i;if(this.cfg.tick)snd(this.cfg.tick);}}this.cfg.onInput(a);}
  set(a){const r=this.cfg.range();a=clamp(a,r[0],r[1]);if(Math.abs(a-this.ang)>1e-5){this.ang=a;this.dirty=true;}if(this.dets())this.det=this.nearestIdx(a);}
  busy(){return!!this.down||this.goal!=null;}
  tick(dt){if(this.down)return;if(this.goal!=null){const d=this.goal-this.ang;if(Math.abs(d)<.0008){const g=this.goal;this.goal=null;this.user(g);}else this.user(this.ang+d*Math.min(1,dt*18));}
    else if(Math.abs(this.vel)>.02&&!this.dets()){this.user(this.ang+this.vel*dt);this.vel*=Math.exp(-dt*5);}}
  size(){const r=this.el.getBoundingClientRect();if(r.width<2)return;const d=Math.min(window.devicePixelRatio||1,2);this.el.width=Math.round(r.width*d);this.el.height=Math.round(r.height*d);this.w=r.width;this.h=r.height;this.d=d;this.R=(r.width/2)/Math.sin(HALF);this.dirty=true;}
  draw(){const x=this.x,w=this.w,h=this.h;if(!w)return;x.setTransform(this.d,0,0,this.d,0,0);x.clearRect(0,0,w,h);
    const cx=w/2,R=this.R,ang=this.ang,k=this.cfg.knurl;
    const g=x.createLinearGradient(0,0,w,0);[[0,'#040405'],[.14,'#111214'],[.36,'#232528'],[.5,'#2f3135'],[.64,'#232528'],[.86,'#111214'],[1,'#040405']].forEach(s=>g.addColorStop(s[0],s[1]));
    x.fillStyle=g;x.fillRect(0,0,w,h);
    const first=Math.ceil((ang-HALF)/k.step)*k.step;
    for(let a=first;a<ang+HALF;a+=k.step){const th=a-ang,c=Math.cos(th),px=cx+R*Math.sin(th),ww=Math.max(.6,k.w*c);
      x.fillStyle='rgba(0,0,0,'+(.62*c).toFixed(3)+')';x.fillRect(px,k.y0,ww,k.y1-k.y0);
      x.fillStyle='rgba(255,255,255,'+(.1*c*c).toFixed(3)+')';x.fillRect(px+ww,k.y0,Math.max(.5,ww*.6),k.y1-k.y0);}
    const marks=this.cfg.marks();
    for(let i=0;i<marks.length;i++){const m=marks[i],th=m.a-ang;if(Math.abs(th)>HALF)continue;const c=Math.cos(th),px=cx+R*Math.sin(th);x.globalAlpha=Math.pow(c,1.3);x.fillStyle=m.color||COL.eng;
      if(m.ty!=null)x.fillRect(px-(m.major?.8:.5),m.ty,m.major?1.6:1,m.major?7:4);
      if(m.label){x.save();x.translate(px,m.ly);x.scale(Math.max(.15,c),1);x.font=(m.small?'500 12px ':'600 15px ')+F_ENG;x.textAlign='center';x.textBaseline='alphabetic';x.fillText(m.label,0,0);x.restore();}}
    x.globalAlpha=1;x.fillStyle='rgba(255,255,255,.07)';x.fillRect(0,0,w,1);x.fillStyle='rgba(0,0,0,.6)';x.fillRect(0,h-1,w,1);this.dirty=false;}
}
const FSPAN=4.6,DNEAR=.45,IRIS_STEP=.3,FSTEP=.42,ZSPAN=3;
const aOfD=d=>FSPAN*(1-DNEAR/Math.max(d,DNEAR)), dOfA=a=>a>=FSPAN-1e-4?1e4:DNEAR/(1-a/FSPAN);
const kmin=()=>kOf(glassOf(S.glass).tmin);
const FOCUS_MARKS=(()=>{const m=[];[.45,.5,.6,.7,.8,1,1.2,1.5,2,3,5,10].forEach(d=>m.push({a:aOfD(d),label:String(d),major:true,ty:19,ly:40}));m.push({a:FSPAN,label:'∞',major:true,ty:19,ly:41});
  [[1.5,"1'6"],[2,"2'"],[2.5,"2'6"],[3,"3'"],[4,"4'"],[5,"5'"],[6,"6'"],[8,"8'"],[10,"10'"],[15,"15'"],[30,"30'"]].forEach(f=>m.push({a:aOfD(f[0]*.3048),label:f[1],small:true,color:COL.amber,ty:45,ly:58}));return m;})();
let irisCache={id:null};
function irisData(){const g=glassOf(S.glass);if(irisCache.id===g.id)return irisCache;const k0=kOf(g.tmin),det=[0],marks=[{a:0,label:String(g.tmin),major:true,ty:18,ly:42}];
  for(let j=Math.ceil(k0*3+.4);j<=27;j++){const k=j/3,a=(k-k0)*IRIS_STEP;det.push(a);const full=j%3===0;if(full&&k-k0>.45)marks.push({a,label:TNAMES[j],major:true,ty:18,ly:42});else marks.push({a,major:false,ty:18});}
  irisCache={id:g.id,det,marks};return irisCache;}
function focalMarks(){const g=glassOf(S.glass);if(g.zoom)return g.focals.map(f=>({a:Math.log(f/g.zoom[0])/Math.log(g.zoom[1]/g.zoom[0])*ZSPAN,label:String(f),major:true,ty:18,ly:42}));return g.focals.map((f,i)=>({a:i*FSTEP,label:String(f),major:true,ty:18,ly:42}));}
const F={cur:1/3,vel:0};
const live={black:0,mb:0,lastHead:null};
const focusRing=new Ring($('#ringFocus'),{range:()=>[0,FSPAN],marks:()=>FOCUS_MARKS,knurl:{step:.05,w:2.6,y0:2,y1:15},
  onInput:a=>{const sh=cur(),d=dOfA(a);sh.focus='free';sh.focusDist=d;F.cur=1/d;F.vel=0;dirty();}});
const irisRing=new Ring($('#ringIris'),{range:()=>[0,(9-kmin())*IRIS_STEP],detents:()=>irisData().det,marks:()=>irisData().marks,tick:'tick',knurl:{step:.03,w:1.2,y0:2,y1:13},
  onInput:a=>{cur().k=kmin()+a/IRIS_STEP;dirty();}});
const focalRing=new Ring($('#ringFocal'),{range:()=>{const g=glassOf(S.glass);return[0,g.zoom?ZSPAN:(g.focals.length-1)*FSTEP];},detents:()=>{const g=glassOf(S.glass);return g.zoom?null:g.focals.map((_,i)=>i*FSTEP);},marks:focalMarks,knurl:{step:.04,w:1.8,y0:2,y1:13},
  onInput:a=>{const sh=cur(),g=glassOf(S.glass);let f;if(g.zoom)f=Math.round(g.zoom[0]*Math.exp(a/ZSPAN*Math.log(g.zoom[1]/g.zoom[0]))*10)/10;else f=g.focals[clamp(Math.round(a/FSTEP),0,g.focals.length-1)];
    if(f===sh.focal)return;retain(()=>{sh.focal=f;});if(!g.zoom){live.black=1;snd('thunk');}dirty();}});
const rings=[focusRing,irisRing,focalRing];
function focalAngle(sh){const g=glassOf(S.glass);if(g.zoom)return Math.log(sh.focal/g.zoom[0])/Math.log(g.zoom[1]/g.zoom[0])*ZSPAN;return Math.max(0,g.focals.indexOf(sh.focal))*FSTEP;}

