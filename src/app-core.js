/* ---------- cast and props ---------- */
const CAST=__PEOPLE__;
// The cast comes from assets/cast.json by way of tools/pack.py. The first person listed is the lead, the second plays opposite.
const WHO=Object.keys(CAST),LEAD=WHO[0],SECOND=WHO[1]||WHO[0];
const DESC={};WHO.forEach(k=>{DESC[k]=CAST[k].desc||'the person';});          // how a prompt refers to someone: "the woman in the black halter top"
const introOf=k=>{const s=CAST[k].intro||DESC[k].replace(/^the /,'a ');return s.charAt(0).toUpperCase()+s.slice(1);};   // how a scene line introduces them
const canSit=k=>!!CAST[k].sit;                                                // sitting needs a seated sheet
const PROPDEF={tube:{name:'Tube light',short:'L',place:'A soft LED tube light on a stand glows'},case:{name:'Flight case',short:'C',place:'A black flight case sits'},rope:{name:'Rope barrier',short:'R',place:'A velvet rope hangs between two posts'}};
const dirOf=(yaw,pitch)=>[Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),-Math.cos(yaw)*Math.cos(pitch)];
const wrapA=a=>Math.atan2(Math.sin(a),Math.cos(a));
const rotTo=(x,z,tx,tz)=>Math.atan2(tx-x,tz-z);          // the way a person turns to face a point

/* ---------- locations ---------- */
// Every place answers the same questions: where may things stand, what is the floor, what is it called in a prompt,
// how is it lit. The jet and the car park bring their answers from Blender; the hall and the field keep them here.
const SETMETA=__SETS__;
const inRect=(r,x,z,m)=>x>r.x0-(m||0)&&x<r.x1+(m||0)&&z>r.z0-(m||0)&&z<r.z1+(m||0);
function mkFree(meta){const b=meta.bounds,S_=meta.solids||[];return(x,z)=>{x=clamp(x,b.x0+.3,b.x1-.3);z=clamp(z,b.z0+.3,b.z1-.3);
  for(let k=0;k<3;k++)for(const r of S_){if(!inRect(r,x,z,.22))continue;const d=[x-(r.x0-.22),(r.x1+.22)-x,z-(r.z0-.22),(r.z1+.22)-z],i=d.indexOf(Math.min.apply(null,d));
    if(i===0)x=r.x0-.23;else if(i===1)x=r.x1+.23;else if(i===2)z=r.z0-.23;else z=r.z1+.23;}
  return[clamp(x,b.x0+.3,b.x1-.3),clamp(z,b.z0+.3,b.z1-.3)];};}
const mkZone=meta=>(x,z)=>{const r=(meta.zones||[]).find(q=>inRect(q,x,z));return r?r.text:meta.fallback||'in the open';};
// the cinema hall
const HALL={hw:5.8,zB:7.6,zF:-7.6,h:5.4,stageZ:-6.1,stageH:.42,rows:[-3.3,-2.1,-.9,.3,1.5,2.7,3.9,5.1],aisle:.7,blockX:4.42,pitch:.62,screen:{x0:-4.6,x1:4.6,z:-7.52}};
const ROWN='ABCDEFGH';
const rowAt=z=>ROWN[HALL.rows.reduce((b,r,i)=>Math.abs(r-z)<Math.abs(HALL.rows[b]-z)?i:b,0)];
const inBlock=x=>{const a=Math.abs(x);return a>HALL.aisle-.08&&a<HALL.blockX+.12;};
function hallFree(x,z){
  x=clamp(x,-HALL.hw+.35,HALL.hw-.35);z=clamp(z,HALL.zF+.5,HALL.zB-.4);
  if(z>HALL.stageZ-.25&&z<HALL.stageZ+.3)z=z<HALL.stageZ?HALL.stageZ-.3:HALL.stageZ+.35;
  if(!inBlock(x)||z<HALL.rows[0]-.5||z>HALL.rows[7]+.68)return[x,z];
  let best=HALL.rows[0]-.52;HALL.rows.forEach(r=>{const g=r+.72;if(Math.abs(g-z)<Math.abs(best-z))best=g;});
  return[x,best];
}
function hallZone(x,z){const ax=Math.abs(x),side=x<0?'left':'right';
  if(z<HALL.stageZ)return'on the stage, in front of the screen';
  if(z<HALL.rows[0]-.4)return ax<1.4?'on the open floor between the stage and the front row':'at the front of the hall, on the '+side;
  if(z>HALL.rows[7]+.66)return ax<1.4?'at the back of the hall, by the doors':'at the back of the hall, on the '+side;
  if(ax<HALL.aisle)return'in the centre aisle, level with row '+rowAt(z);
  if(ax>HALL.blockX)return'in the '+side+' aisle, level with row '+rowAt(z);
  return'between the seats of rows '+rowAt(z-.6)+' and '+rowAt(z+.6)+', '+side+' of the aisle';}
const compass=(p,w)=>{const fx=Math.sin(p.rot),fz=Math.cos(p.rot);return fz<-.7?w[0]:fz>.7?w[1]:fx<0?w[2]:w[3];};
const toward=(p,x,z,a,b,c)=>{const d=Math.abs(wrapA(rotTo(p.x,p.z,x,z)-p.rot));return d<.7?a:d>2.4?b:c;};
// the flower field: gentle ground that rises ahead, so someone on the rise stands against the sky
const fieldRaw=(x,z)=>2.4/(1+Math.exp((z+12)/3.6))+.28*Math.sin(x*.16+.8)*Math.cos(z*.13)+.55*Math.sin(x*.045)*Math.sin(z*.05+1)+10*smooth(55,230,Math.hypot(x,z))*(.55+.45*Math.sin(Math.atan2(z,x)*3+1.3));
const fieldH=(x,z)=>fieldRaw(x,z)-fieldRaw(0,0);
const FIELD_SUN=[-.287,.375,-.881];
const shot=(scene,x,z,h,focal,t,focus,support,moves)=>({scene,x,z,h,focal,k:kOf(t),focus,focusDist:6,support,moves});
const LOCS={
 hall:{name:'Cinema hall',blurb:'Dark, almost empty, the film playing',
  meta:{bounds:{x0:-HALL.hw,x1:HALL.hw,z0:HALL.zF,z1:HALL.zB},ceil:4.9,set_text:'A modern cinema hall, dark and almost empty: charcoal walls lined with thin vertical strips of warm light, small spots scattered in a black ceiling, rows of plush grey recliners, a wide screen above a low stage.'},
  spec:{id:'hall',file:'theatre.js',fog:.012},gain:{a:7,b:1},fogc:[.0005,.006,0],stageExp:1.5,air:'A little haze hangs in the projector beam and gives the room depth.',
  floorY:(x,z)=>z<HALL.stageZ?HALL.stageH:0,free:hallFree,zone:hallZone,facing:p=>compass(p,['facing the screen','back to the screen','turned toward the left wall','turned toward the right wall']),
  light0:'film',lights:{
   film:{label:'Film playing',desc:'The screen lights the room.',a:.2,b:1,tint:[1,1,1],lamp:[.55,1],sky:[0,0,0],text:'The film on the screen is the main light: cool, moving and uneven on faces and seat backs. The wall strips are dimmed to thin warm lines.'},
   house:{label:'House lights',desc:'Strips and spots up, screen idle.',a:1,b:.16,tint:[1,1,1],lamp:[1,1],sky:[0,0,0],text:'House lights are up: the warm strips wash the walls, the ceiling spots pool on the carpet, and the screen is a pale idle rectangle.'},
   dark:{label:'Blackout',desc:'Only the film. Faces come and go.',a:.045,b:1.3,tint:[1,1,1],lamp:[.3,1],sky:[0,0,0],text:'Almost dark. Only the film lights the room, and faces come and go with it.'}},
  // The opening scenes are written for a woman in the lead and a man opposite her. Change the cast, and rewrite these lines to suit.
  defaults:()=>({people:[canSit(LEAD)?seated('p1',LEAD,'hall',6):{id:'p1',who:LEAD,x:-1.2,z:-4.6,rot:Math.PI},{id:'p2',who:SECOND,x:1.85,z:6.35,rot:3.0}],props:[{id:'o1',type:'tube',x:-2.0,z:-4.9,rot:-.9}],cur:1,shots:[
   shot(introOf(LEAD)+(canSit(LEAD)?' sits alone in the front row of':' stands alone at the front of')+' an empty cinema and watches the film. Its light moves across her face.',-4.7,6.8,1.75,35,2.8,'p1','sticks',['push']),
   shot('She hears the doors open behind her. Her eyes leave the screen, but she does not turn around.',-.6,-5.85,1.1,35,2.3,'p1','shoulder',['rack']),
   shot(introOf(SECOND)+' waits at the back of the hall, watching her.',-.54,-5.2,1.55,100,2.3,'p2','sticks',[])]})},
 jet:SETMETA.jet&&{name:'Private jet',blurb:'Cream leather, walnut, window light',meta:SETMETA.jet,
  spec:{id:'jet',file:'jet.js',fog:.004},gain:{a:.6,b:.42},fogc:[.002,.004,0],stageExp:1.2,air:'Fine dust shows in the shafts of window light.',
  floorY:()=>0,facing:p=>compass(p,['facing the cockpit','facing aft','turned toward the left-hand windows','turned toward the right-hand windows']),
  light0:'day',lights:{
   day:{label:'Daylight',desc:'Sun through the windows.',a:.3,b:1,tint:[1,.98,.94],lamp:[.45,.3],sky:[0,0,0],text:'Daylight pours through the oval windows and lies in soft patches across the ceiling and the leather; the cabin lamps are barely on.'},
   golden:{label:'Golden hour',desc:'Low warm sun, long patches.',a:.45,b:.8,tint:[1,.68,.4],lamp:[.6,.26],sky:[0,0,0],text:'Low golden sun comes through the windows on one side, warm on faces and leather, with the cabin lamps glowing along the ceiling.'},
   night:{label:'Night flight',desc:'Cabin lamps only.',a:1,b:.03,tint:[.5,.6,1],lamp:[.9,.02],sky:[0,0,0],text:'Night outside. Only the warm ceiling lines and the small reading lights light the cabin; the windows are black.'}},
  // Whoever has a seated sheet takes the front seat; the other stands in the aisle.
  defaults:()=>(canSit(SECOND)?{people:[{id:'p1',who:LEAD,x:-.05,z:.3,rot:Math.PI},seated('p2',SECOND,'jet',0)],props:[],cur:2,shots:[
   shot(introOf(LEAD)+' stands in the aisle of a private jet, one hand on a seat back. At the front of the cabin a man sits facing her.',0,4.6,1.45,35,2.8,'p1','sticks',['push']),
   shot('She turns her head toward the window light and lets out a breath.',.22,-2.5,1.5,75,2.3,'p1','shoulder',[]),
   shot(introOf(SECOND)+' sits in a cream leather seat by the window, looking up at her.',.3,-1.75,1.3,35,2.3,'p2','sticks',['rack'])]}
  :{people:[canSit(LEAD)?seated('p1',LEAD,'jet',0):{id:'p1',who:LEAD,x:-.05,z:-2.4,rot:0},{id:'p2',who:SECOND,x:-.05,z:.3,rot:Math.PI}],props:[],cur:2,shots:[
   shot(introOf(SECOND)+' stands in the aisle of a private jet with his back to us. At the front of the cabin a woman '+(canSit(LEAD)?'sits':'stands')+' facing him.',0,4.6,1.45,35,2.8,'p2','sticks',['push']),
   shot('He looks down the cabin at her and says nothing.',.22,-2.5,1.5,75,2.3,'p2','shoulder',[]),
   shot(introOf(LEAD)+(canSit(LEAD)?' sits in a cream leather seat by the window, hands in her lap,':' stands at the front of the cabin,')+' looking up the aisle at him.',-.25,-1.6,1.22,35,2.3,'p1','sticks',['rack'])]})},
 lot:SETMETA.lot&&{name:'Car park',blurb:'A black 1960s sports coupe at golden hour',meta:SETMETA.lot,
  spec:{id:'lot',file:'lot.js',fog:.0035,mats:{asphalt:{target:[.085,.083,.086]},chrome:{target:[.26,.26,.27],env:.6}},sky:{tex:'sky-lot.jpg',u:.27,sun:SETMETA.lot.sun||[-.45,.24,.86],disc:null}},gain:{a:1,b:1.5},fogc:[0,.0015,.06],stageExp:2.2,air:'A faint haze softens the far lights.',
  floorY:()=>0,facing:p=>toward(p,0,0,'facing the car','back to the car','side-on to the car'),
  light0:'golden',lights:{
   golden:{label:'Golden hour',desc:'Low sun, long shadows.',a:.12,b:1,tint:[1.14,.93,.76],lamp:[.14,1],sky:[1,1,1],text:'Golden hour: a low sun behind the car throws long shadows across the asphalt and rims everything in warm light; the sky mirrors in the black paint.'},
   dusk:{label:'Dusk',desc:'Lamps coming on, sky still glowing.',a:1,b:.2,tint:[.6,.7,1],lamp:[1,.4],sky:[.34,.34,.4],text:'Dusk: the lamp posts have come on and pool warm light on the asphalt, the sky still glows blue and orange, and the car is a dark shape with bright reflections.'},
   night:{label:'Night',desc:'Lamp posts and headlights.',a:1.5,b:.012,tint:[.4,.5,1],lamp:[1.3,.1],sky:[.02,.025,.04],text:'Night: only the sodium lamp posts and the car’s own lights; the distance is black with scattered city lights.'}},
  defaults:()=>({people:[{id:'p1',who:LEAD,x:-1.5,z:-.3,rot:-2.84},{id:'p2',who:SECOND,x:.9,z:-3.4,rot:3.0}],props:[],cur:0,shots:[
   Object.assign(shot(introOf(LEAD)+' stands by the driver’s door of a black 1960s sports coupe in an empty car park at sunset. The sky runs across the bonnet. She does not get in.',-3.6,-4.6,1.25,35,2.8,'p1','sticks',['push']),{aim:[0,.6,0]}),
   shot('She looks down at the keys in her hand, then up past the lens.',-2.7,-3.7,1.5,75,2.3,'p1','shoulder',[]),
   shot(introOf(SECOND)+' stands in front of the car with the low sun behind him.',.3,-7.4,.5,50,2.3,'p2','sticks',['push'])]})},
 field:{name:'Flower field',blurb:'Blue and white flowers, a big sky',
  meta:{bounds:{x0:-13,x1:13,z0:-17,z1:9},ceil:9,fallback:'in the open meadow',labels:[{x:-5.6,z:-16.2,text:'sun'}],zones:[{x0:-13,x1:13,z0:-17,z1:-10.5,text:'up on the rise, against the sky'},{x0:-13,x1:13,z0:-10.5,z1:-6,text:'on the slope of the rise'}],
   set_text:'A wide meadow in summer, thick with tall grass, blue cornflowers and white daisies, rising gently to a low ridge under a deep blue sky with towering sunlit clouds.'},
  spec:{id:'field',field:true,fog:.0026,height:fieldH,flora:'flora.webp',plants:15000,sky:{tex:'sky-field.jpg',u:.27,sun:FIELD_SUN,disc:[60,54,42]}},gain:{a:1,b:1},fogc:[0,.002,.2],stageExp:.75,air:'Pollen and thin haze hang in the backlight.',
  floorY:fieldH,sitOn:'low among the flowers',facing:p=>toward(p,p.x+FIELD_SUN[0]*50,p.z+FIELD_SUN[2]*50,'facing the sun','back to the sun','side-on to the sun'),
  light0:'day',lights:{
   day:{label:'Afternoon',desc:'High bright clouds, soft backlight.',a:0,b:1,tint:[1,.97,.9],lamp:[0,1],sky:[1,1,1],text:'A bright afternoon: the sun sits low behind a towering white cloud, backlighting the grass and petals so they glow at the edges.'},
   golden:{label:'Golden hour',desc:'Everything warm and long.',a:0,b:.8,tint:[1,.7,.42],lamp:[0,.9],sky:[1.05,.8,.6],text:'Golden hour: warm low light rakes through the flowers, every stem is rim-lit, and the sky has turned pale gold near the sun.'},
   dusk:{label:'Blue hour',desc:'After sunset, cool and quiet.',a:0,b:.12,tint:[.55,.7,1],lamp:[0,.15],sky:[.16,.2,.32],text:'Blue hour: the sun is gone, the meadow is cool and even, and the last light is a pale band at the horizon.'}},
  defaults:()=>({people:[{id:'p1',who:LEAD,x:.4,z:-3.0,rot:.12},{id:'p2',who:SECOND,x:-1.6,z:-13.5,rot:3.1}],props:[],cur:0,shots:[
   shot('A man stands on the rise of a flower meadow with his back to us, a dark shape against a huge bright cloud. Wind moves through the grass.',1.4,3.4,.62,35,2.3,'p2','shoulder',['push']),
   shot(introOf(LEAD)+' turns from the sun toward the lens, squinting a little, hair lifting in the wind.',1.2,.5,1.45,75,2.3,'p1','shoulder',[]),
   shot('The two of them far apart in the meadow, small under the sky.',7,7.5,2.6,35,2.8,'p1','sticks',['craneUp'])]})}
};
Object.keys(LOCS).forEach(k=>{const l=LOCS[k];if(!l){delete LOCS[k];return;}l.id=k;if(!l.free)l.free=mkFree(l.meta);if(!l.zone)l.zone=mkZone(l.meta);});
let LOC=LOCS.hall;
/* ---------- sitting ---------- */
// where the seats are: the spot for the spine, the way the seat faces, and what a prompt calls it. A place without seats gets an apple box.
const SEATS={
 hall:(()=>{const xs=[1.01,1.63,2.25,2.87,3.49,4.11],out=[];HALL.rows.forEach((r,k)=>[-1,1].forEach(sd=>xs.forEach((x,i)=>out.push({x:sd*x,z:r+.08,rot:Math.PI,text:'in row '+ROWN[k]+', seat '+(sd<0?6-i:7+i)+', facing the screen'}))));return out;})(),
 jet:[[-.62,-3.4,0,'in the front left seat, facing aft'],[-.62,-1.4,1,'in the second seat on the left, facing the cockpit'],[-.62,1.2,1,'in the third seat on the left, facing the cockpit'],[-.62,3.0,1,'in the rear left seat, facing the cockpit'],[.62,-3.4,0,'in the front right seat, facing aft'],[.62,-1.4,1,'in the second seat on the right, facing the cockpit']]
  .map(s=>({x:s[0],z:s[1]+(s[2]?.14:-.14),rot:s[2]?Math.PI:0,text:s[3]}))
};
const metaOf=p=>(p.pose&&CAST[p.who][p.pose])||CAST[p.who];           // the sheet for the pose someone is in
const seatOf=p=>(p.pose==='sit'&&SEATS[LOC.id]&&SEATS[LOC.id][p.seat])||null;
const seated=(id,who,loc,i)=>{const s=SEATS[loc][i];return{id,who,pose:'sit',seat:i,x:s.x,z:s.z,rot:s.rot};};
const floorY=(x,z)=>LOC.floorY(x,z);
const freeSpot=(x,z)=>LOC.free(x,z);
const zoneOf=(x,z)=>LOC.zone(x,z);
const facingWord=p=>LOC.facing(p);
const clampCam=sh=>{const b=LOC.meta.bounds;sh.x=clamp(sh.x,b.x0+.15,b.x1-.15);sh.z=clamp(sh.z,b.z0+.15,b.z1-.15);sh.h=clamp(sh.h,floorY(sh.x,sh.z)+.2,floorY(sh.x,sh.z)+LOC.meta.ceil-.05);sh.pitch=clamp(sh.pitch,-1.25,1.25);};

/* ---------- state ---------- */
const bodyOf=id=>BODIES.find(b=>b.id===id), glassOf=id=>GLASS.find(g=>g.id===id);
function eyeOf(p){return[p.x,floorY(p.x,p.z)+metaOf(p).eye,p.z];}
function aimAt(sh,p){const e=Array.isArray(p)?p:eyeOf(p);sh.yaw=Math.atan2(e[0]-sh.x,-(e[2]-sh.z));sh.pitch=Math.atan2(e[1]-.04-sh.h,Math.max(.05,Math.hypot(e[0]-sh.x,e[2]-sh.z)));}
// the example blocking of a place: people, props and three camera setups aimed at whoever they focus on
function freshSet(id){const l=LOCS[id],keep=LOC;LOC=l;const d=l.defaults();d.light=l.light0;d.sel='cam';
  d.shots.forEach(sh=>{sh.h+=floorY(sh.x,sh.z);if(sh.aim){aimAt(sh,sh.aim);sh.lock=false;delete sh.aim;}else aimAt(sh,d.people.find(p=>p.id===sh.focus));});LOC=keep;return d;}   // a shot may aim at a point and still focus on a person
function DEFAULT(){const s=Object.assign({v:7,mode:'stage',loc:'hall',name:'Late show',body:'alexa35',glass:'cseries',era:2020,genre:'drama',aspect:2.39,locked:false,amp:1.5,sound:true,n:3,sets:{}},freshSet('hall'));return s;}
function usedFor(bodyId,glassId,A){const b=bodyOf(bodyId),g=glassOf(glassId),As=A/g.sq;let uw,uh;if(As>b.w/b.h){uw=b.w;uh=b.w/As;}else{uh=b.h;uw=b.h*As;}return{b,g,uw,uh};}
const okSet=d=>d&&Array.isArray(d.shots)&&d.shots.length&&d.shots.every(x=>typeof x.x==='number'&&typeof x.yaw==='number'&&Array.isArray(x.moves))&&Array.isArray(d.people)&&d.people.every(p=>CAST[p.who])&&Array.isArray(d.props)&&d.props.every(p=>PROPDEF[p.type]);
function load(){try{const s=JSON.parse(localStorage.getItem('opengate.v7')||'null');
  if(s&&s.v===7&&LOCS[s.loc]&&bodyOf(s.body)&&glassOf(s.glass)&&okSet(s)){
    s.cur=clamp(s.cur|0,0,s.shots.length-1);s.mode='stage';s.sets=s.sets||{};Object.keys(s.sets).forEach(k=>{if(!LOCS[k]||!okSet(s.sets[k]))delete s.sets[k];});
    if(!LOCS[s.loc].lights[s.light])s.light=LOCS[s.loc].light0;return s;}}catch(e){}return null;}
let S=load()||DEFAULT();
LOC=LOCS[S.loc];
let saveT=0;
function save(){clearTimeout(saveT);saveT=setTimeout(()=>{try{localStorage.setItem('opengate.v7',JSON.stringify(S));}catch(e){}},400);}
const cur=()=>S.shots[S.cur];
function opt(sh,fmul){const u=usedFor(S.body,S.glass,S.aspect),f=sh.focal*(fmul||1),N=Math.pow(2,sh.k/2);return{b:u.b,g:u.g,uw:u.uw,uh:u.uh,f,N,vfov:2*Math.atan(u.uh/(2*f)),hfov:2*Math.atan(u.uw*u.g.sq/(2*f))};}
let uiDirty=true;
function dirty(){uiDirty=true;save();}
function retain(fn){fn();}
function fitShot(sh,g){if(g.zoom)sh.focal=clamp(sh.focal,g.zoom[0],g.zoom[1]);else sh.focal=g.focals.reduce((a,b)=>Math.abs(b-sh.focal)<Math.abs(a-sh.focal)?b:a);sh.k=clamp(sh.k,kOf(g.tmin),9);sh.moves=sh.moves.filter(id=>!MV[id].zoom||g.zoom);}
function mutPackage(fn){fn();const g=glassOf(S.glass);S.shots.forEach(sh=>fitShot(sh,g));Object.keys(S.sets).forEach(k=>S.sets[k].shots.forEach(sh=>fitShot(sh,g)));}
function setPackage(fn){if(S.locked){note(LOCKMSG);return false;}mutPackage(fn);dirty();return true;}
// each place keeps its own people, props, cameras and light; the camera package travels with you
const SETKEYS=['people','props','shots','cur','light','sel'];
function stashSet(){const d={};SETKEYS.forEach(k=>{d[k]=S[k];});S.sets[S.loc]=d;}
function takeSet(id){const d=S.sets[id]||freshSet(id);delete S.sets[id];S.loc=id;LOC=LOCS[id];SETKEYS.forEach(k=>{S[k]=d[k];});const g=glassOf(S.glass);S.shots.forEach(sh=>fitShot(sh,g));S.cur=clamp(S.cur|0,0,S.shots.length-1);}
const personOf=id=>S.people.find(p=>p.id===id);
const pLabel=p=>{const same=S.people.filter(q=>q.who===p.who);return CAST[p.who].label+(same.length>1?' '+(same.indexOf(p)+1):'');};
// sitting: in a seat where the place has seats, on an apple box where it has none
const sitText=p=>{const s=seatOf(p);return s?s.text:(LOC.sitOn||'on an apple box')+' '+zoneOf(p.x,p.z)+', '+facingWord(p);};
const whereText=p=>p.pose==='sit'?'sits '+sitText(p):'stands '+zoneOf(p.x,p.z)+', '+facingWord(p);
function seatAt(p,x,z){const L=SEATS[LOC.id];let b=-1,bd=1e9;L.forEach((s,i)=>{if(S.people.some(q=>q!==p&&q.pose==='sit'&&q.seat===i))return;const d=Math.hypot(s.x-x,s.z-z);if(d<bd){bd=d;b=i;}});
  if(b<0)return false;const s=L[b];p.seat=b;p.x=s.x;p.z=s.z;p.rot=s.rot;return true;}
// the next seat over, for the arrow keys
function seatStep(p,dx,dz){const L=SEATS[LOC.id],l=Math.hypot(dx,dz)||1;dx/=l;dz/=l;let b=-1,bs=1e9;
  L.forEach((s,i)=>{if(S.people.some(q=>q!==p&&q.pose==='sit'&&q.seat===i))return;const a=(s.x-p.x)*dx+(s.z-p.z)*dz,c=Math.abs((s.x-p.x)*dz-(s.z-p.z)*dx);if(a<.15)return;const sc=a+3*c;if(sc<bs){bs=sc;b=i;}});
  if(b>=0){const s=L[b];p.seat=b;p.x=s.x;p.z=s.z;p.rot=s.rot;}}
function sitDown(p){p.pose='sit';delete p.seat;if(SEATS[LOC.id])seatAt(p,p.x,p.z);}
function standUp(p){const had=seatOf(p);delete p.pose;delete p.seat;if(had){const f=freeSpot(p.x,p.z);p.x=f[0];p.z=f[1];}}
const pDesc=p=>{const same=S.people.filter(q=>q.who===p.who),i=same.indexOf(p);return(i>0?'a second ':'')+(i>0?DESC[p.who].replace(/^the /,''):DESC[p.who]);};

/* ---------- where the camera is and what it looks at ---------- */
// the subject of a shot: the person in focus, or the point the lens is focused on
function subjectOf(sh){const p=sh.focus!=='free'&&personOf(sh.focus);if(p)return{who:p,p:eyeOf(p)};
  const d=dirOf(sh.yaw,sh.pitch),f=clamp(sh.focusDist,.4,40);return{who:null,p:[sh.x+d[0]*f,sh.h+d[1]*f,sh.z+d[2]*f]};}
// who a rack focus goes to: the other person nearest the middle of the frame
function rackTarget(sh){const sub=subjectOf(sh),d=dirOf(sh.yaw,sh.pitch);let best=null,bs=-2;
  S.people.forEach(p=>{if(sub.who===p)return;const e=eyeOf(p),v=[e[0]-sh.x,e[1]-sh.h,e[2]-sh.z],l=Math.hypot(v[0],v[1],v[2])||1,c=(v[0]*d[0]+v[1]*d[1]+v[2]*d[2])/l;if(c>bs){bs=c;best=p;}});
  return bs>.5?best:null;}
// camera moves are written around the subject: distance, angle around it, height, sideways travel, pan and tilt
function baseSt(sh){const sub=subjectOf(sh).p,dx=sh.x-sub[0],dz=sh.z-sub[2],dist=Math.max(.05,Math.hypot(dx,dz));
  return{sub,dist,az:Math.atan2(dx,dz),height:sh.h,truck:0,pan:0,tilt:0,fmul:1,focusT:null,pan0:wrapA(sh.yaw-Math.atan2(-dx,dz)),tilt0:sh.pitch-Math.atan2(sub[1]-sh.h,dist)};}
function poseOf(st){const sa=Math.sin(st.az),ca=Math.cos(st.az),ax=st.sub[0]+st.truck*ca,az=st.sub[2]-st.truck*sa,b=LOC.meta.bounds;
  const x=clamp(ax+sa*st.dist,b.x0+.12,b.x1-.12),z=clamp(az+ca*st.dist,b.z0+.12,b.z1-.12),f=floorY(x,z),y=clamp(st.height,f+.2,f+LOC.meta.ceil-.05),d=Math.max(.05,Math.hypot(ax-x,az-z));
  return{pos:[x,y,z],yaw:Math.atan2(ax-x,-(az-z))+st.pan0-st.pan,pitch:Math.atan2(st.sub[1]-y,d)+st.tilt0+st.tilt};}
const dist3=(sh,p)=>Math.hypot(p[0]-sh.x,p[1]-sh.h,p[2]-sh.z);
const subjDist=sh=>dist3(sh,subjectOf(sh).p);
const vhOf=(sh,o)=>subjDist(sh)*o.uh/o.f;
// where the lens is around a person: 0 in front of them, positive toward their left
const aroundOf=(sh,p)=>wrapA(Math.atan2(sh.x-p.x,sh.z-p.z)-p.rot);

/* ---------- words ---------- */
const fmtM=d=>d>=150?'infinity':(d<10?d.toFixed(1):String(Math.round(d)))+' m';
const fmtF=f=>String(Math.round(f));
function fmtT(k,g){if(Math.abs(k-kOf(g.tmin))<.03)return String(g.tmin);return TNAMES[clamp(Math.round(k*3),0,27)];}
function shotSize(vh){
  if(vh>9)return['Extreme wide shot','the subject is a small figure in the place','EWS'];
  if(vh>4.2)return['Wide shot','the whole body with the place around it','WS'];
  if(vh>2.3)return['Full shot','head to toe','FS'];
  if(vh>1.5)return['Medium wide shot','from the knees up','MWS'];
  if(vh>1)return['Medium shot','from the waist up','MS'];
  if(vh>.62)return['Medium close-up','chest and head','MCU'];
  if(vh>.36)return['Close-up','the face fills the frame','CU'];
  return['Extreme close-up','eyes and mouth only','ECU'];
}
function heightWord(h){if(h<.7)return'lens near the ground, looking up';if(h<1.3)return'lens at seated height';if(h<1.85)return'lens at eye level';if(h<2.6)return'lens just above head height, looking slightly down';return'a high angle from above';}
function aroundWord(th){const d=th*57.3,a=Math.abs(d),side=d>0?'left':'right';
  if(a<20)return'straight on';if(a<65)return'three-quarter view from the subject’s '+side;if(a<115)return'in profile from the subject’s '+side;
  if(a<160)return'from behind, over the subject’s '+side+' shoulder';return'from directly behind';}
function persp(o){const hf=o.hfov*57.3;
  if(hf>65)return'Wide-angle perspective: the place falls away small and far, and anything near the lens looms.';
  if(hf>40)return'Slightly wide perspective: the space feels open around the subject.';
  if(hf>22)return'Natural perspective, close to how the eye judges distance.';
  if(hf>10)return'Long-lens perspective: the background is pulled up close and stacked behind the subject.';
  return'Telephoto compression: far lights and figures stack flat directly behind the subject.';}
function dofOf(o,sm){const f=o.f,N=o.N,c=Math.hypot(o.uw,o.uh)/1400,s=Math.max(sm*1000,f*1.2),Hh=f*f/(N*c)+f;const near=s*(Hh-f)/(Hh+s-2*f),far=s<Hh?s*(Hh-f)/(Hh-s):Infinity;return{near:near/1000,far:far/1000,total:(far-near)/1000};}
function ampBlur(){return 1+(S.amp-1)*.8;}
function placeText(){const parts=[LOC.meta.set_text||''];
  S.people.forEach(p=>parts.push(cap(pDesc(p))+' '+whereText(p)+'.'));
  S.props.forEach(p=>parts.push(PROPDEF[p.type].place+' '+zoneOf(p.x,p.z)+'.'));
  return parts.join(' ');}
function irisText(sh,o){const g=o.g,s=subjDist(sh),d=dofOf(o,s),T='T'+fmtT(sh.k,g);
  let a;
  if(d.total<.12)a=T+'. Razor-thin focus, about '+Math.max(1,Math.round(d.total*100))+' cm deep: the eyes are sharp and the ears and shoulders are already soft.';
  else if(d.total<.6)a=T+'. Shallow depth of field: the subject is sharp and separates cleanly from a soft background.';
  else if(d.total<3)a=T+'. Moderate depth of field: the subject and what is right around them are sharp; the background is soft but readable.';
  else a=T+'. Deep focus: sharp from the nearest foreground to the far distance.';
  const disc=(o.f*o.f/(o.N*(Math.max(s*1000,o.f*1.2)-o.f)))/o.uh*100*ampBlur();
  let shape=g.shape; if(g.id==='bspeed'&&sh.k-kOf(g.tmin)<.6)shape='round';
  const b=disc>5?' Lights in the background become large, clean '+shape+' discs.':disc>1.8?' Lights in the background soften into small '+shape+' discs.':' Distant lights stay small points.';
  return a+b;}
function focusText(sh){const sub=subjectOf(sh);
  if(sub.who)return'Focus is pulled by hand and rests on the eyes of '+pDesc(sub.who)+'. It lags a beat when they move toward or away from the lens, then finds them again. Anything close to the lens passes as a soft blur.';
  const d=sh.focusDist;
  if(d>150)return'Focus is set at infinity: the far distance is sharp and everything near is soft.';
  return'Focus is set by hand at '+fmtM(d)+'. What is nearer or farther falls soft.';}
function glassText(g,sh){if(g.id!=='bspeed')return g.text;const tri=sh.k-kOf(g.tmin)>=.6;
  return'Zeiss Super Speed glass from the 1970s: lower contrast and a soft halo around lamps, '+(tri?'with triangular out-of-focus highlights from its three-blade iris.':'glowing wide open, with round highlights that turn triangular as the iris closes.');}
function rackWords(sh,fromB){const sub=subjectOf(sh),t=rackTarget(sh),a=sub.who?pDesc(sub.who):'the point it was set on',b=t?pDesc(t):'the far background';
  return'focus is pulled by hand from '+(fromB?b:a)+' to '+(fromB?a:b)+'; it goes a little too far and comes back';}
function moveText(sh){
  const sup=sh.support==='shoulder',parts=[];
  parts.push(sup?'Shot from the shoulder by one operator. The frame is never completely still: it floats a little with their breathing and weight shifts for the whole shot, with a faint uneven roll, even while nothing happens.':'Camera on a tripod with a fluid head. The frame moves only when the operator moves it.');
  if(!sh.moves.length)parts.push(sup?'The operator stays where they are and keeps the frame on the subject.':'No camera move.');
  else{const joins=['first ','then ','after that ','finally '];let onB=false;
    sh.moves.forEach((id,i)=>{let t=MV[id][sup?'sh':'st'];if(id==='rack'){t=rackWords(sh,onB);onB=!onB;}parts.push(cap((sh.moves.length>1?joins[Math.min(i,3)]:'')+t)+'.');});}
  const neg=['one continuous shot','no cuts','no speed ramps'];if(!sh.moves.some(m=>MV[m].zoom))neg.push('no zooms');if(!sh.moves.some(m=>m==='arcL'||m==='arcR'))neg.push('no orbit');
  parts.push(cap(neg.join(', '))+'.');return parts.join(' ');}
function eraAt(y){y=clamp(y,1950,2020);const i=Math.min(ERAS.length-2,Math.floor((y-1950)/10)),a=ERAS[i],b=ERAS[i+1],t=(y-a.y)/10,m=k=>lerp(a[k],b[k],t),v=k=>a[k].map((x,j)=>lerp(x,b[k][j],t));
  return{slope:v('slope'),offset:v('offset'),power:v('power'),sat:m('sat'),grainMul:m('grainMul'),grainAdd:m('grainAdd'),hal:m('hal'),bloomMul:m('bloomMul'),bleach:m('bleach'),veil:m('veil'),weave:m('weave')};}
const eraNear=y=>ERAS[clamp(Math.round((y-1950)/10),0,ERAS.length-1)];
const aspectLabel=a=>(ASPECTS.find(x=>Math.abs(x[0]-a)<.01)||[0,a.toFixed(2)+':1'])[1];
function frameText(sh,o){const sub=subjectOf(sh),d=dist3(sh,sub.p),sz=shotSize(d*o.uh/o.f),hw=heightWord(sh.h-floorY(sh.x,sh.z));
  let s=sz[0]+': '+sz[1]+'. '+fmtF(sh.focal)+'mm'+(o.g.sq>1?' anamorphic':'')+' lens, ';
  if(sub.who)s+='camera '+fmtM(d)+' from '+pDesc(sub.who)+', '+hw+', '+aroundWord(aroundOf(sh,sub.who))+'. ';
  else s+='camera '+zoneOf(sh.x,sh.z)+', '+hw+'. ';
  return s+persp(o);}
const HOUSE2='Light comes only from sources that exist in the scene; no direct flash. Natural motion blur. The image is slightly soft, not digitally sharp.';
function buildSegs(sh){
  const o=opt(sh),g=o.g,segs=[];
  segs.push({k:'scene',tag:'Scene',text:sh.scene.trim()||'Describe what happens in the shot.'});
  segs.push({k:'place',tag:'Place',text:placeText()});
  segs.push({k:'light',tag:'Light',text:LOC.lights[S.light].text});
  segs.push({k:'frame',tag:'Frame',text:frameText(sh,o)});
  segs.push({k:'move',tag:'Move',text:moveText(sh)});
  if(S.genre!=='general')segs.push({k:'genre',tag:'Genre',text:GENRES[S.genre].text});
  segs.push({k:'focus',tag:'Focus',text:focusText(sh)});
  segs.push({k:'iris',tag:'Iris',text:irisText(sh,o)});
  segs.push({k:'body',tag:'Body',text:o.b.text});
  segs.push({k:'glass',tag:'Glass',text:glassText(g,sh)});
  segs.push({k:'era',tag:'Era',text:eraNear(S.era).text});
  segs.push({k:'house',tag:'House',text:HOUSE2+' '+LOC.air});
  segs.push({k:'gate',tag:'Gate',text:aspectLabel(S.aspect)+' frame.'});
  return segs;}
const plainPrompt=sh=>buildSegs(sh).map(s=>s.text).join('\n\n');
const shotId=i=>'1'+String.fromCharCode(65+i);
