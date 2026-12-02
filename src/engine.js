/* ---------- the place and the lens ---------- */
// One WebGL scene. A location is a set built in Blender with path-traced light baked into its vertices (or, for the field,
// built here), photo cut-outs of people relit by light probes, and the lens pipeline on top: depth of field, iris-shaped
// highlights, streaks, bloom, distortion, grade, grain.
const vf=$('#vf');
const GL=(function(){
  try{
  if(!window.THREE)return null;
  const T=THREE,canvas=$('#gl');
  const renderer=new T.WebGLRenderer({canvas,antialias:false,alpha:false,powerPreference:'high-performance'});
  renderer.setPixelRatio(1);
  const hdr=!!(renderer.extensions.get('EXT_color_buffer_float')||renderer.extensions.get('EXT_color_buffer_half_float'));
  const TYPE=hdr?T.HalfFloatType:T.UnsignedByteType;
  const NEAR=.08,FAR=600;
  const scene=new T.Scene();scene.background=new T.Color(0,0,0);
  const cam=new T.PerspectiveCamera(30,2.39,NEAR,FAR);
  const V3=(x,y,z)=>new T.Vector3(x,y,z);
  const white=new T.DataTexture(new Uint8Array([255,255,255,255]),1,1,T.RGBAFormat);white.needsUpdate=true;
  const loader=new T.TextureLoader();
  const maxAniso=Math.min(8,renderer.capabilities.getMaxAnisotropy());

  // shared uniforms
  const U={
    uFocus:{value:3},uA:{value:0},uMaxCoc:{value:28},uMaxSprite:{value:120},uEdge:{value:0},uAspect:{value:2.39},uAniso:{value:new T.Vector2(1,1)},
    uNear:{value:NEAR},uFar:{value:FAR},uRes:{value:new T.Vector2(2,2)},uTexel:{value:new T.Vector2(.5,.5)},uRS:{value:3.5},
    uPxPerUnit:{value:1000},uCat:{value:0},uBlades:{value:9},uPoly:{value:0},uRing:{value:0},uLoca:{value:0},uBladeRot:{value:Math.PI/6},
    uOcc:{value:.97},uStreak:{value:0},uStreakTint:{value:new T.Vector3(.25,.5,1)},tDepth:{value:null},uLamp:{value:new T.Vector2(1,1)}
  };
  const pick=(...ks)=>{const o={};ks.forEach(k=>o[k]=U[k]);return o;};
  // light the page can change without a new bake: layer A (lamps), layer B (the big source), the sky, a long shadow for the sun
  const L={
    uHouse:{value:new T.Vector3(1,1,1)},uScreen:{value:new T.Vector3(1,1,1)},uFogCol:{value:new T.Vector3()},uFogD:{value:.012},
    uBlob:{value:[0,1,2,3,4,5].map(()=>new T.Vector4(0,0,1,0))},uLPos:{value:[V3(0,-50,0),V3(0,-50,0)]},uLCol:{value:[V3(0,0,0),V3(0,0,0)]},
    tSky:{value:white},uSky:{value:new T.Vector4(0,0,0,0)},uSkyGain:{value:new T.Vector3(0,0,0)},uSunXZ:{value:new T.Vector3(0,1,0)},uTime:{value:0}
  };
  const LIGHTFN=`
    uniform vec3 uLPos[2]; uniform vec3 uLCol[2];
    vec3 movable(vec3 p,vec3 n){ vec3 s=vec3(0.0); for(int i=0;i<2;i++){ vec3 d=uLPos[i]-p; float d2=dot(d,d); s+=uLCol[i]*max(dot(n,d*inversesqrt(d2)),0.0)/(d2+0.2); } return s; }`;
  const TRI=`
    uniform sampler2D tAlb; uniform float uTile,uDesat; uniform vec3 uTint;
    vec3 albedo(vec3 p,vec3 n){ vec3 w=pow(abs(n),vec3(6.0)); w/=(w.x+w.y+w.z);
      vec3 c=texture2D(tAlb,p.zy*uTile).rgb*w.x+texture2D(tAlb,p.xz*uTile).rgb*w.y+texture2D(tAlb,p.xy*uTile).rgb*w.z;
      c=pow(c,vec3(2.2)); return mix(c,vec3(dot(c,vec3(0.3,0.6,0.1))),uDesat)*uTint; }`;
  // the sky is one wide photograph wrapped around the horizon; mirrors on the set reflect it
  const SKYFN=`
    uniform sampler2D tSky; uniform vec4 uSky; uniform vec3 uSkyGain;
    vec3 skyAt(vec3 d){ float u=fract(atan(d.x,-d.z)/6.2831853+uSky.x); float el=clamp(asin(clamp(d.y,0.0,1.0))/1.2217,0.004,0.996);
      float w=(1.0-smoothstep(0.0,0.07,u))*0.5+smoothstep(0.93,1.0,u)*0.5;
      vec3 c=mix(texture2D(tSky,vec2(u,el)).rgb,texture2D(tSky,vec2(1.0-u,el)).rgb,w);
      return pow(c,vec3(2.2))*uSkyGain*mix(0.22,1.0,smoothstep(-0.12,0.0,d.y)); }`;
  const SHADE=`
    uniform float uSheen,uGloss,uEnv,uF0; uniform vec3 uFogCol; uniform float uFogD;
    ${SKYFN}
    vec3 finish(vec3 a,vec3 irr,vec3 n,vec3 w){ vec3 v=cameraPosition-w; float dist=length(v); v/=dist; float nv=max(dot(n,v),0.0); float fr=pow(1.0-nv,5.0);
      vec3 col=a*irr; col+=irr*pow(1.0-nv,3.0)*uSheen*(a*0.7+0.03); col+=irr*uGloss*(0.04+0.96*fr)*(1.0-uEnv*uSky.y);
      if(uEnv>0.0){ vec3 r=reflect(-v,n); vec3 e=uSky.y>0.5?skyAt(r):irr*1.4; col+=e*uEnv*(uF0+(1.0-uF0)*fr); }
      return mix(uFogCol,col,exp(-dist*uFogD)); }`;
  const setVS=`
    attribute vec3 colA; attribute vec3 colB; uniform float uSA,uSB;
    varying vec3 vW; varying vec3 vN; varying vec3 vA; varying vec3 vB;
    void main(){ vW=position; vN=normal; vA=colA*colA*uSA; vB=colB*colB*uSB; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.0); }`;
  const setFS=`
    varying vec3 vW; varying vec3 vN; varying vec3 vA; varying vec3 vB;
    uniform vec3 uHouse,uScreen,uSunXZ; uniform vec4 uBlob[6];
    ${TRI} ${LIGHTFN} ${SHADE}
    void main(){ vec3 n=normalize(vN); if(!gl_FrontFacing) n=-n;
      float low=1.0-smoothstep(0.0,0.9,vW.y),occ=1.0,sh=1.0; vec2 sd=uSunXZ.xy; float sl=uSunXZ.z;
      for(int i=0;i<6;i++){ vec2 d=vW.xz-uBlob[i].xy; occ*=1.0-uBlob[i].w*low*exp(-dot(d,d)/(uBlob[i].z*uBlob[i].z));
        if(sl>0.0){ float al=dot(d,sd),ac=abs(dot(d,vec2(-sd.y,sd.x))); sh*=1.0-0.8*step(0.01,uBlob[i].w)*low*smoothstep(0.0,0.25,al)*(1.0-smoothstep(sl*0.6,sl,al))*(1.0-smoothstep(0.1,0.24+al*0.04,ac)); } }
      vec3 irr=vA*uHouse*occ+vB*uScreen*occ*sh+movable(vW,n);
      gl_FragColor=vec4(finish(albedo(vW,n),irr,n,vW),1.0); }`;
  // props and anything else that moves: lit by the nearest light probes instead of a bake
  const dynVS=`
    varying vec3 vW; varying vec3 vN; varying vec3 vO;
    void main(){ vec4 w=modelMatrix*vec4(position,1.0); vW=w.xyz; vO=position; vN=normalize(mat3(modelMatrix)*normal); gl_Position=projectionMatrix*viewMatrix*w; }`;
  const AMB=`
    uniform vec3 uAmb[6];
    vec3 ambient(vec3 n){ vec3 s=n*n; return s.x*(n.x>0.0?uAmb[0]:uAmb[1])+s.y*(n.y>0.0?uAmb[2]:uAmb[3])+s.z*(n.z>0.0?uAmb[4]:uAmb[5]); }`;
  const dynFS=`
    varying vec3 vW; varying vec3 vN; varying vec3 vO;
    ${TRI} ${LIGHTFN} ${SHADE} ${AMB}
    void main(){ vec3 n=normalize(vN); if(!gl_FrontFacing) n=-n;
      vec3 irr=ambient(n)*(0.55+0.45*smoothstep(0.0,0.5,vW.y))+movable(vW,n);
      gl_FragColor=vec4(finish(albedo(vO,normalize(vN)),irr,n,vW),1.0); }`;
  // a lamp you can see: full strength in focus; as it blurs the sprite pass takes over and draws it as a disc
  const lampVS=`varying float vZ; void main(){ vec4 mv=modelViewMatrix*vec4(position,1.0); vZ=-mv.z; gl_Position=projectionMatrix*mv; }`;
  const lampFS=`
    varying float vZ; uniform vec3 uCol; uniform float uRad,uLay,uFocus,uA,uPxPerUnit; uniform vec2 uLamp;
    void main(){ float r=abs(uA*(vZ-uFocus)/vZ); float w=max(uRad*uPxPerUnit/vZ,0.6); gl_FragColor=vec4(uCol*mix(uLamp.x,uLamp.y,uLay)*(1.0-smoothstep(0.0,1.0,r/(w*1.5+1.0))),1.0); }`;
  const lampMat=(col,rad,lay)=>new T.ShaderMaterial({vertexShader:lampVS,fragmentShader:lampFS,uniforms:Object.assign({uCol:{value:V3(col[0],col[1],col[2])},uRad:{value:rad},uLay:{value:lay==='B'?1:0}},pick('uFocus','uA','uPxPerUnit','uLamp'))});

  // the cinema hall's materials (its file predates material tables); newer sets carry their own
  const HALLMATS={
    fabric:{tex:'tex-fabric.jpg',tile:2.5,desat:1,target:[.125,.112,.1],sheen:1.1},
    carpet:{tex:'tex-carpet.jpg',tile:.5,desat:.82,target:[.05,.047,.045],sheen:.25},
    wallfab:{tex:'tex-wall.jpg',tile:1,desat:1,target:[.052,.046,.041],sheen:.35},
    wood:{tex:'tex-wood.jpg',tile:.83,desat:.55,target:[.06,.05,.042],gloss:.22},
    door:{tex:'tex-wood.jpg',tile:.83,desat:.4,target:[.045,.038,.032],gloss:.25},
    ceiling:{target:[.014,.014,.015]},black:{target:[.01,.01,.01],gloss:.02},frame:{target:[.02,.02,.02],gloss:.25},metal:{target:[.2,.19,.18],gloss:.9},
    em_strip:{emit:[7,5.3,3.5],rad:.011},em_led:{emit:[5,4,2.6],rad:.014},em_down:{emit:[9,6.8,4.4],rad:.036},em_exit:{emit:[.5,4.2,1.5],rad:.09},em_booth:{emit:[10,10.5,11],rad:.1},em_port:{emit:[1.6,1.05,.55],rad:.12}
  };
  const PROPMATS={frame:{target:[.02,.02,.02],gloss:.25},metal:{target:[.2,.19,.18],gloss:.9},wood:{tex:'tex-wood.jpg',tile:.83,desat:1,target:[.035,.035,.038],gloss:.15},rope:{tex:'tex-fabric.jpg',tile:2.5,desat:1,target:[.22,.02,.03],sheen:1}};
  const texCache={};
  function texture(file,done){
    if(!file)return white;
    if(texCache[file]){const c=texCache[file];if(done){if(c.waiters)c.waiters.push(done);else done(c);}return c.tex;}
    const entry={waiters:done?[done]:[],mean:[.2,.2,.2]};texCache[file]=entry;
    entry.tex=loader.load(file,t=>{
      try{const c=document.createElement('canvas');c.width=c.height=32;const x=c.getContext('2d');x.drawImage(t.image,0,0,32,32);const d=x.getImageData(0,0,32,32).data;let s=[0,0,0];
        for(let i=0;i<d.length;i+=4)for(let k=0;k<3;k++)s[k]+=Math.pow(d[i+k]/255,2.2);entry.mean=s.map(v=>v/1024);}catch(e){}
      entry.waiters.forEach(f=>f(entry));entry.waiters=null;
    });
    entry.tex.wrapS=entry.tex.wrapT=T.MirroredRepeatWrapping;entry.tex.anisotropy=maxAniso;
    return entry.tex;
  }
  function surfaceUniforms(def){
    const t=def.target||[.1,.1,.1],lum=.3*t[0]+.6*t[1]+.1*t[2];
    const u={tAlb:{value:white},uTile:{value:def.tile||1},uDesat:{value:def.desat==null?0:def.desat},uTint:{value:V3(t[0],t[1],t[2])},uSheen:{value:def.sheen||0},uGloss:{value:def.gloss||0},
      uEnv:{value:def.env||0},uF0:{value:clamp(lum*1.6,.04,.9)},uFogCol:L.uFogCol,uFogD:L.uFogD,uLPos:L.uLPos,uLCol:L.uLCol,tSky:L.tSky,uSky:L.uSky,uSkyGain:L.uSkyGain};
    if(def.tex){u.uTint.value.set(0,0,0);u.tAlb.value=texture(def.tex,e=>{
      if(def.raw){u.uTint.value.set(def.raw,def.raw,def.raw);return;}
      const m=e.mean,d=u.uDesat.value,l=.3*m[0]+.6*m[1]+.1*m[2];
      u.uTint.value.set(t[0]/Math.max(lerp(m[0],l,d),1e-3),t[1]/Math.max(lerp(m[1],l,d),1e-3),t[2]/Math.max(lerp(m[2],l,d),1e-3));});}
    return u;
  }
  const setU=(def,sa,sb)=>Object.assign(surfaceUniforms(def),{uSA:{value:sa},uSB:{value:sb},uHouse:L.uHouse,uScreen:L.uScreen,uBlob:L.uBlob,uSunXZ:L.uSunXZ});
  const setMat=(def,sa,sb)=>new T.ShaderMaterial({vertexShader:setVS,fragmentShader:setFS,uniforms:setU(def,sa,sb)});
  const setGroup=new T.Group();scene.add(setGroup);
  let pickables=[],PROBES=null,spec=null,hasFilm=false;
  const film={tex:null,crop:new T.Vector4(.1,.2,.8,.6),avg:[.4,.5,.6],shot:0,t:0,px:null};
  const screenU={tFilm:{value:white},uCrop:{value:film.crop},uGain:{value:1},uHouse:L.uHouse,uRect:{value:new T.Vector4(-4.6,1,9.2,3.85)},uSA:{value:1}};
  const screenMat=new T.ShaderMaterial({uniforms:screenU,
    vertexShader:`attribute vec3 colA; uniform float uSA; uniform vec4 uRect; varying vec2 vUv; varying vec3 vA; void main(){ vUv=(position.xy-uRect.xy)/uRect.zw; vA=colA*colA*uSA; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.0); }`,
    fragmentShader:`varying vec2 vUv; varying vec3 vA; uniform sampler2D tFilm; uniform vec4 uCrop; uniform float uGain; uniform vec3 uHouse;
      void main(){ vec3 c=pow(texture2D(tFilm,uCrop.xy+vUv*uCrop.zw).rgb,vec3(2.2)); float e=min(min(vUv.x,1.0-vUv.x)*60.0,min(vUv.y,1.0-vUv.y)*30.0); gl_FragColor=vec4(c*uGain*clamp(e,0.0,1.0)+0.75*vA*uHouse,1.0); }`});
  // the sky itself: a dome that never gets closer
  const skyMesh=new T.Mesh(new T.SphereGeometry(400,48,24),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,depthTest:false,uniforms:{tSky:L.tSky,uSky:L.uSky,uSkyGain:L.uSkyGain},
    vertexShader:`varying vec3 vD; void main(){ vD=position; vec4 p=projectionMatrix*viewMatrix*vec4(position+cameraPosition,1.0); gl_Position=p.xyww; }`,
    fragmentShader:`varying vec3 vD; ${SKYFN} void main(){ vec3 d=normalize(vD); gl_FragColor=vec4(d.y<-0.02?vec3(0.0):skyAt(vec3(d.x,max(d.y,0.0),d.z)),1.0); }`}));
  skyMesh.frustumCulled=false;skyMesh.renderOrder=-10;skyMesh.visible=false;scene.add(skyMesh);

  // ---- sprites: every lamp is drawn as its own disc so the blur takes the shape of the iris
  const LINZ='float linZ(float d){return uNear*uFar/(uFar-d*(uFar-uNear));}';
  const add={transparent:true,depthTest:false,depthWrite:false,blending:T.CustomBlending,blendEquation:T.AddEquation,blendSrc:T.OneFactor,blendDst:T.OneFactor};
  const pg=new T.PlaneGeometry(2,2);
  const MAXB=320,bulbG=new T.InstancedBufferGeometry();bulbG.index=pg.index;bulbG.setAttribute('position',pg.attributes.position);
  const bPos=new Float32Array(MAXB*3),bCol=new Float32Array(MAXB*3),bRad=new Float32Array(MAXB),bDir=new Float32Array(MAXB*4);
  const bA={p:new T.InstancedBufferAttribute(bPos,3),c:new T.InstancedBufferAttribute(bCol,3),r:new T.InstancedBufferAttribute(bRad,1),d:new T.InstancedBufferAttribute(bDir,4)};
  bulbG.setAttribute('iPos',bA.p);bulbG.setAttribute('iCol',bA.c);bulbG.setAttribute('iRad',bA.r);bulbG.setAttribute('iDir',bA.d);bulbG.instanceCount=0;
  let nStatic=0;
  const FACING='float facing(vec3 p,vec3 d){ return dot(d,d)<0.01?1.0:smoothstep(-0.05,0.3,dot(d,normalize(cameraPosition-p))); }';
  const bokehMat=new T.ShaderMaterial(Object.assign({uniforms:pick('uFocus','uA','uMaxSprite','uEdge','uAspect','uAniso','uNear','uFar','uRes','uPxPerUnit','uCat','uBlades','uPoly','uRing','uLoca','uBladeRot','uOcc','tDepth','uLamp'),
   vertexShader:`
    attribute vec3 iPos; attribute vec3 iCol; attribute float iRad; attribute vec4 iDir;
    uniform float uFocus,uA,uMaxSprite,uEdge,uAspect,uPxPerUnit,uCat; uniform vec2 uAniso,uRes,uLamp;
    varying vec2 vQ; varying vec3 vCol; varying float vZ; varying float vR; varying vec2 vCat; varying float vSign;
    ${FACING}
    void main(){
      vec4 mv=viewMatrix*vec4(iPos,1.0); float z=-mv.z;
      vQ=position.xy; vCol=vec3(0.0); vZ=z; vR=1.0; vCat=vec2(0.0); vSign=0.0;
      if(z<0.15){ gl_Position=vec4(2.0,2.0,2.0,1.0); return; }
      vec4 clip=projectionMatrix*mv; vec2 ndc=clip.xy/clip.w;
      float c=uA*(z-uFocus)/z; vec2 q=ndc*0.5*vec2(uAspect,1.0);
      float rd=min(abs(c)+uEdge*dot(q,q),uMaxSprite);
      float r0=max(iRad*uPxPerUnit/z,0.6);
      vec2 rad=vec2(r0+rd*uAniso.x,r0+rd);
      float k=(r0*r0)/(rad.x*rad.y);
      vCol=iCol*mix(uLamp.x,uLamp.y,iDir.w)*pow(k,0.75)*smoothstep(0.0,1.0,rd/(r0*1.5+1.0))*facing(iPos,iDir.xyz);
      vR=rad.y; vSign=c;
      vCat=-normalize(q+vec2(1e-5))*uCat*min(length(q)*2.0,1.5)*(rd/(rd+r0));
      clip.xy+=position.xy*rad*2.0/uRes*clip.w; gl_Position=clip;
    }`,
   fragmentShader:`
    uniform sampler2D tDepth; uniform vec2 uRes; uniform float uNear,uFar,uBlades,uPoly,uRing,uLoca,uBladeRot,uOcc;
    varying vec2 vQ; varying vec3 vCol; varying float vZ; varying float vR; varying vec2 vCat; varying float vSign;
    ${LINZ}
    void main(){
      float d=length(vQ); float ang=atan(vQ.y,vQ.x)+uBladeRot; float seg=6.2831853/uBlades;
      float pr=cos(3.14159265/uBlades)/cos(mod(ang,seg)-seg*0.5);
      float dn=d/mix(1.0,pr,uPoly);
      float aa=clamp(1.6/vR,0.02,0.5);
      float a=1.0-smoothstep(1.0-aa,1.0,dn);
      a*=1.0-smoothstep(1.0-aa,1.0,length(vQ-vCat));
      if(a<=0.002) discard;
      float sz=linZ(texture2D(tDepth,gl_FragCoord.xy/uRes).x);
      if(sz<vZ*uOcc-0.05) discard;
      float edge=smoothstep(0.55,0.98,dn);
      vec3 col=vCol*(1.0+uRing*(edge*1.5-0.3));
      vec3 fr=vSign>0.0?vec3(0.82,1.12,0.86):vec3(1.14,0.82,1.12);
      col*=mix(vec3(1.0),fr,uLoca*edge*clamp(abs(vSign)/6.0,0.0,1.0));
      gl_FragColor=vec4(col*a,a);
    }`},add));
  const streakMat=new T.ShaderMaterial(Object.assign({uniforms:pick('uNear','uFar','uRes','uPxPerUnit','uStreak','uStreakTint','tDepth','uLamp','uOcc'),
   vertexShader:`
    precision highp sampler2D;
    attribute vec3 iPos; attribute vec3 iCol; attribute float iRad; attribute vec4 iDir;
    uniform sampler2D tDepth; uniform float uNear,uFar,uPxPerUnit,uStreak,uOcc; uniform vec2 uRes,uLamp; uniform vec3 uStreakTint;
    varying vec2 vQ; varying vec3 vCol;
    ${LINZ} ${FACING}
    void main(){
      vQ=position.xy; vCol=vec3(0.0);
      vec4 mv=viewMatrix*vec4(iPos,1.0); float z=-mv.z;
      vec4 clip=projectionMatrix*mv; vec2 ndc=clip.xy/max(clip.w,1e-4);
      float lum=dot(iCol,vec3(0.3,0.5,0.2))*mix(uLamp.x,uLamp.y,iDir.w)*facing(iPos,iDir.xyz);
      // only small hard sources streak; a window or a soft panel does not
      float I=lum*(iRad*iRad)/max(z*z,0.01)*6.0e4*uStreak*(1.0-smoothstep(0.06,0.16,iRad));
      if(z<0.2||abs(ndc.x)>1.25||abs(ndc.y)>1.05||I<1.0){ gl_Position=vec4(2.0,2.0,2.0,1.0); return; }
      float sz=linZ(texture2D(tDepth,ndc*0.5+0.5).x);
      if(sz<z*uOcc-0.1){ gl_Position=vec4(2.0,2.0,2.0,1.0); return; }
      float Ic=min(I,8.0);
      float len=uRes.x*0.13*sqrt(Ic); float th=max(2.0,uRes.y*0.006)*2.2;
      vCol=mix(iCol/max(dot(iCol,vec3(0.3,0.5,0.2)),1e-3),uStreakTint,0.82)*Ic*0.3;
      clip.xy+=position.xy*vec2(len,th)*2.0/uRes*clip.w; gl_Position=clip;
    }`,
   fragmentShader:`
    varying vec2 vQ; varying vec3 vCol;
    void main(){ float ax=abs(vQ.x); float h=1.0/(1.0+pow(ax*7.0,1.5)); h*=1.0-smoothstep(0.6,1.0,ax); float v=exp(-vQ.y*vQ.y*9.0); gl_FragColor=vec4(vCol*h*v,1.0); }`},add));
  // a strip light out of focus is a bar with rounded ends: one sprite per strip, as wide as the blur
  const MAXS=96,lineG=new T.InstancedBufferGeometry();lineG.index=pg.index;lineG.setAttribute('position',pg.attributes.position);
  const sA=new Float32Array(MAXS*3),sB=new Float32Array(MAXS*3),sC=new Float32Array(MAXS*3),sR=new Float32Array(MAXS*2);
  const lA={a:new T.InstancedBufferAttribute(sA,3),b:new T.InstancedBufferAttribute(sB,3),c:new T.InstancedBufferAttribute(sC,3),r:new T.InstancedBufferAttribute(sR,2)};
  lineG.setAttribute('iA',lA.a);lineG.setAttribute('iB',lA.b);lineG.setAttribute('iCol',lA.c);lineG.setAttribute('iRad',lA.r);lineG.instanceCount=0;
  let nStrips=0;
  const lineMat=new T.ShaderMaterial(Object.assign({uniforms:pick('uFocus','uA','uMaxSprite','uAniso','uNear','uFar','uRes','uPxPerUnit','uOcc','tDepth','uLamp'),
   vertexShader:`
    attribute vec3 iA; attribute vec3 iB; attribute vec3 iCol; attribute vec2 iRad;
    uniform float uFocus,uA,uMaxSprite,uPxPerUnit,uNear; uniform vec2 uAniso,uRes,uLamp;
    varying vec2 vQ; varying vec2 vQa; varying vec2 vQb; varying vec4 vRW; varying vec2 vZZ; varying vec3 vCol;
    void main(){
      vCol=vec3(0.0); vQ=vec2(0.0); vQa=vec2(0.0); vQb=vec2(1.0); vRW=vec4(1.0); vZZ=vec2(1.0);
      vec4 a=viewMatrix*vec4(iA,1.0), b=viewMatrix*vec4(iB,1.0); float za=-a.z, zb=-b.z; float N=uNear*2.0;
      if((za<N&&zb<N)||uA<0.01){ gl_Position=vec4(2.0,2.0,2.0,1.0); return; }
      if(za<N){ a=mix(a,b,(N-za)/(zb-za)); za=N; } if(zb<N){ b=mix(b,a,(N-zb)/(za-zb)); zb=N; }
      vec4 ca=projectionMatrix*a, cb=projectionMatrix*b; vec2 s=vec2(uAniso.x,1.0);
      vec2 qa=ca.xy/ca.w*0.5*uRes/s, qb=cb.xy/cb.w*0.5*uRes/s;
      float ra=min(abs(uA*(za-uFocus)/za),uMaxSprite), rb=min(abs(uA*(zb-uFocus)/zb),uMaxSprite);
      float wa=max(iRad.x*uPxPerUnit/za,0.7), wb=max(iRad.x*uPxPerUnit/zb,0.7);
      vec2 d=qb-qa; float len=length(d); vec2 dir=len>1e-3?d/len:vec2(0.0,1.0); vec2 nor=vec2(-dir.y,dir.x);
      float e=position.x*0.5+0.5; float R=mix(ra+wa,rb+wb,e)+1.0;
      vec2 q=mix(qa,qb,e)+dir*position.x*R+nor*position.y*R;
      vQ=q; vQa=qa; vQb=qb; vRW=vec4(ra+wa,rb+wb,wa,wb); vZZ=vec2(za,zb); vCol=iCol*mix(uLamp.x,uLamp.y,iRad.y);
      gl_Position=vec4(q*s/(0.5*uRes),0.0,1.0);
    }`,
   fragmentShader:`
    uniform sampler2D tDepth; uniform vec2 uRes; uniform float uNear,uFar,uOcc;
    varying vec2 vQ; varying vec2 vQa; varying vec2 vQb; varying vec4 vRW; varying vec2 vZZ; varying vec3 vCol;
    ${LINZ}
    void main(){
      vec2 pa=vQ-vQa, ba=vQb-vQa; float h=clamp(dot(pa,ba)/max(dot(ba,ba),1e-4),0.0,1.0); float dist=length(pa-ba*h);
      float R=mix(vRW.x,vRW.y,h), w=mix(vRW.z,vRW.w,h), r=R-w;
      float aa=1.0-smoothstep(R-1.5,R,dist); if(aa<=0.002) discard;
      float z=mix(vZZ.x,vZZ.y,h); float sz=linZ(texture2D(tDepth,gl_FragCoord.xy/uRes).x); if(sz<z*uOcc-0.05) discard;
      float prof=sqrt(max(1.0-(dist/R)*(dist/R),0.0))*1.27;
      gl_FragColor=vec4(vCol*(w/R)*prof*smoothstep(0.0,1.0,r/(w*1.5+1.0))*aa,aa);
    }`},add));
  const spriteScene=new T.Scene();
  const bokeh=new T.Mesh(bulbG,bokehMat);bokeh.frustumCulled=false;spriteScene.add(bokeh);
  const streaks=new T.Mesh(bulbG,streakMat);streaks.frustumCulled=false;spriteScene.add(streaks);
  const bars=new T.Mesh(lineG,lineMat);bars.frustumCulled=false;spriteScene.add(bars);
  function setBulb(i,p,c,r,d,lay){bPos.set(p,i*3);bCol.set(c,i*3);bRad[i]=r;const dd=d||[0,0,0];bDir.set([dd[0],dd[1],dd[2],lay==='B'?1:0],i*4);}
  function setStrip(i,a,b,c,r,lay){sA.set(a,i*3);sB.set(b,i*3);sC.set(c,i*3);sR[i*2]=r;sR[i*2+1]=lay==='B'?1:0;}
  const flushSprites=()=>{bulbG.instanceCount=nStatic;lineG.instanceCount=nStrips;Object.values(bA).forEach(a=>{a.needsUpdate=true;});Object.values(lA).forEach(a=>{a.needsUpdate=true;});};

  // ---- a location: empty the stage, then build the new place
  function clearSet(){
    while(setGroup.children.length){const m=setGroup.children.pop();if(m.geometry&&m.geometry!==pg)m.geometry.dispose();}
    pickables=[];PROBES=null;nStatic=0;nStrips=0;hasFilm=false;skyMesh.visible=false;L.uSky.value.set(0,0,0,0);L.uSunXZ.value.set(0,1,0);flushSprites();
  }
  function applySky(s){
    if(!s.sky)return;
    const t=loader.load(s.sky.tex);t.wrapS=T.RepeatWrapping;t.wrapT=T.ClampToEdgeWrapping;t.minFilter=T.LinearFilter;t.generateMipmaps=false;
    L.tSky.value=t;const sun=s.sky.sun,az=Math.atan2(sun[0],-sun[2])/6.2831853;
    L.uSky.value.set(s.sky.u-az,1,0,0);skyMesh.visible=true;
    const hl=Math.hypot(sun[0],sun[2])||1;L.uSunXZ.value.set(-sun[0]/hl,-sun[2]/hl,Math.min(9,1.75*hl/Math.max(sun[1],.12)));
    if(s.sky.disc&&nStatic<MAXB)setBulb(nStatic++,[sun[0]*300,sun[1]*300,sun[2]*300],s.sky.disc,3.2,null,'B');
  }
  // one binary file from Blender: geometry, two baked light layers, lamps, probes
  function buildFile(buf,s){
    const dv=new DataView(buf);if(dv.getUint32(0,true)!==0x54474F31)throw new Error('not a set file');
    const hl=dv.getUint32(4,true),head=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,8,hl))),base=8+hl;
    const bmin=head.bmin,ext=[head.bmax[0]-bmin[0],head.bmax[1]-bmin[1],head.bmax[2]-bmin[2]],mats=head.mats||HALLMATS;
    head.chunks.forEach(c=>{
      // a chunk may carry finer positions (over its own bounds) and 16-bit normals: mirror paint and thin spokes need them
      const fine=c.posl!=null,q=new Uint16Array(buf,base+(fine?c.posl:c.pos),c.nv*3),pos=new Float32Array(c.nv*3),p0=fine?c.lmin:bmin,pe=fine?[c.lmax[0]-p0[0],c.lmax[1]-p0[1],c.lmax[2]-p0[2]]:ext;
      for(let i=0;i<c.nv*3;i++)pos[i]=p0[i%3]+q[i]/65535*pe[i%3];
      const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(pos,3));
      g.setAttribute('normal',new T.BufferAttribute(c.nrm16!=null?new Int16Array(buf,base+c.nrm16,c.nv*3):new Int8Array(buf,base+c.nrm,c.nv*3),3,true));
      g.setAttribute('colA',new T.BufferAttribute(new Uint16Array(buf,base+c.ca,c.nv*3),3,true));
      g.setAttribute('colB',new T.BufferAttribute(new Uint16Array(buf,base+c.cb,c.nv*3),3,true));
      g.setIndex(new T.BufferAttribute(c.idx32?new Uint32Array(buf,base+c.idx,c.ni):new Uint16Array(buf,base+c.idx,c.ni),1));
      g.computeBoundingSphere();g.computeBoundingBox();
      const def=Object.assign({},mats[c.mat]||{target:[.05,.05,.05]},(s.mats||{})[c.mat]);let m;   // the page may adjust a material without a new bake
      if(c.mat==='screen'&&head.room){const r=head.room.screen;screenU.uRect.value.set(r.x0,r.y0,r.x1-r.x0,r.y1-r.y0);screenU.uSA.value=head.scaleA;m=screenMat;hasFilm=true;}
      else if(def.emit)m=lampMat(def.emit,def.rad||.02,def.layer);
      else m=setMat(def,head.scaleA,head.scaleB);
      const mesh=new T.Mesh(g,m);mesh.frustumCulled=false;mesh.name=c.mat;setGroup.add(mesh);
      if(!def.emit)pickables.push(mesh);
    });
    (head.bulbs||[]).forEach(b=>{if(nStatic>=MAXB-14)return;setBulb(nStatic++,b.p,b.c.map(v=>v*(head.v>=2?1:1.6)),b.r,b.d||(b.k==='down'?[0,-1,0]:null),b.layer);});
    (head.strips||[]).forEach(t=>{if(nStrips>=MAXS-4)return;setStrip(nStrips++,t.a,t.b,t.c||HALLMATS.em_strip.emit,t.r||.011,t.layer);});
    const P=head.probes,n=P.xs.length*P.ys.length*P.zs.length*18;
    PROBES={xs:P.xs,ys:P.ys,zs:P.zs,a:new Float32Array(buf.slice(base+P.a,base+P.a+n*4)),b:new Float32Array(buf.slice(base+P.b,base+P.b+n*4))};
  }
  // the flower field is built here: rolling ground, thousands of plant cut-outs, a sun
  const floraU={tFlora:{value:white},uScreen:L.uScreen,uSunDir:{value:V3(0,1,0)},uFogCol:L.uFogCol,uFogD:L.uFogD,uTime:L.uTime};
  const floraMat=new T.ShaderMaterial({uniforms:floraU,side:T.DoubleSide,
    vertexShader:`
      attribute vec3 iPos; attribute vec4 iInfo; uniform float uTime; varying vec2 vUv; varying vec3 vW; varying float vT;
      void main(){ vec3 tc=cameraPosition-iPos; tc.y=0.0; tc=normalize(tc+vec3(1e-4,0.0,0.0)); vec3 right=vec3(tc.z,0.0,-tc.x);
        float up=position.y*0.5+0.5, h=iInfo.x, w=h*0.667; float cell=iInfo.y;
        float sway=(sin(uTime*1.3+iInfo.z+iPos.x*0.31)*0.04+sin(uTime*2.7+iInfo.z*1.7+iPos.z*0.4)*0.014)*up*up*h;
        vec3 p=iPos+right*(position.x*w*0.5+sway)+vec3(0.0,up*h,0.0);
        vUv=vec2((mod(cell,4.0)+position.x*0.5+0.5)/4.0,(1.0-floor(cell/4.0)+up)/2.0); vW=p; vT=iInfo.w;
        gl_Position=projectionMatrix*viewMatrix*vec4(p,1.0); }`,
    fragmentShader:`
      uniform sampler2D tFlora; uniform vec3 uScreen,uSunDir,uFogCol; uniform float uFogD; varying vec2 vUv; varying vec3 vW; varying float vT;
      void main(){ vec4 t=texture2D(tFlora,vUv); if(t.a<0.42) discard;
        vec3 v=cameraPosition-vW; float dist=length(v); v/=dist; float back=pow(max(dot(-v,uSunDir),0.0),3.0);
        vec3 a=pow(t.rgb,vec3(2.2))*vT; vec3 col=a*uScreen*(0.3+0.4*max(uSunDir.y,0.0)+0.85*back);
        gl_FragColor=vec4(mix(uFogCol,col,exp(-dist*uFogD)),1.0); }`});
  function buildField(s){
    const H=s.height,sun=s.sky.sun,N=150,half=75,nv=(N+1)*(N+1),pos=new Float32Array(nv*3),nor=new Float32Array(nv*3),ca=new Float32Array(nv*3),cb=new Float32Array(nv*3),idx=new Uint32Array(N*N*6);
    const warp=t=>Math.sign(t)*Math.pow(Math.abs(t),1.7);            // fine near the middle, coarse far away
    for(let j=0;j<=N;j++)for(let i=0;i<=N;i++){const x=warp(i/N*2-1)*half*4,z=warp(j/N*2-1)*half*4,k=(j*(N+1)+i)*3,y=H(x,z),e=.4;
      const nx=H(x-e,z)-H(x+e,z),nz=H(x,z-e)-H(x,z+e),l=Math.hypot(nx,2*e,nz);pos.set([x,y,z],k);nor.set([nx/l,2*e/l,nz/l],k);
      const nd=Math.max(0,(nx*sun[0]+2*e*sun[1]+nz*sun[2])/l),v=Math.sqrt(.34+.95*nd);cb.set([v,v,v],k);}
    let q=0;for(let j=0;j<N;j++)for(let i=0;i<N;i++){const a=j*(N+1)+i,b=a+1,c=a+N+1,d=c+1;idx.set([a,c,b,b,c,d],q);q+=6;}
    const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(pos,3));g.setAttribute('normal',new T.BufferAttribute(nor,3));
    g.setAttribute('colA',new T.BufferAttribute(ca,3));g.setAttribute('colB',new T.BufferAttribute(cb,3));g.setIndex(new T.BufferAttribute(idx,1));g.computeBoundingSphere();g.computeBoundingBox();
    const ground=new T.Mesh(g,setMat({tex:'tex-meadow.jpg',tile:.3,raw:.62,target:[.1,.1,.1]},1,1));ground.frustumCulled=false;setGroup.add(ground);pickables.push(ground);
    // plants: denser near the middle of the field, thinning out with distance
    let seed=11;const rnd=()=>{seed|=0;seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};
    const M=s.plants||15000,ip=new Float32Array(M*3),ii=new Float32Array(M*4),cells=[0,3,6,6,0,3,1,2,5,7,4,1,2,7,5,6];
    for(let i=0;i<M;i++){const r=4+56*Math.pow(rnd(),1.55)*(i%9===0?1:.42),a=rnd()*6.2832,x=Math.cos(a)*r*(rnd()<.5?1:.8)+(rnd()-.5)*8,z=Math.sin(a)*r-3+(rnd()-.5)*8;
      const c=cells[Math.floor(rnd()*cells.length)];ip.set([x,H(x,z)-.03,z],i*3);ii.set([(c===6?.36:.58)*(.7+rnd()*.6),c,rnd()*6.28,.75+rnd()*.4],i*4);}
    const fg=new T.InstancedBufferGeometry();fg.index=pg.index;fg.setAttribute('position',pg.attributes.position);
    fg.setAttribute('iPos',new T.InstancedBufferAttribute(ip,3));fg.setAttribute('iInfo',new T.InstancedBufferAttribute(ii,4));fg.instanceCount=M;
    const ft=loader.load(s.flora);ft.anisotropy=maxAniso;floraU.tFlora.value=ft;floraU.uSunDir.value.set(sun[0],sun[1],sun[2]);
    const fm=new T.Mesh(fg,floraMat);fm.frustumCulled=false;setGroup.add(fm);
    // open air: the same light everywhere, so the probes are worked out, not baked
    const face=d=>{const nd=Math.max(0,d[0]*sun[0]+d[1]*sun[1]+d[2]*sun[2]);const sk=d[1]>0?.5:d[1]<0?.1:.3;return[.95*nd+sk*.8,.95*nd+sk*.95,.95*nd+sk*1.15];};
    const six=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]].map(face),a=new Float32Array(8*18),b=new Float32Array(8*18);
    for(let p=0;p<8;p++)six.forEach((c,f)=>b.set(c,p*18+f*3));
    PROBES={xs:[-200,200],ys:[-5,30],zs:[-200,200],a,b};
  }
  // light arriving at a point from six directions, read from the probes: [layer A x6, layer B x6], each rgb
  const bracket=(arr,v)=>{const n=arr.length,up=arr[n-1]>arr[0];let i=0;while(i<n-2&&(up?v>arr[i+1]:v<arr[i+1]))i++;return[i,clamp((v-arr[i])/(arr[i+1]-arr[i]),0,1)];};
  const probeOut=new Float32Array(36);
  function probe(x,y,z){
    probeOut.fill(0);if(!PROBES)return probeOut;
    const P=PROBES,nx=P.xs.length,nz=P.zs.length,bx=bracket(P.xs,x),by=bracket(P.ys,y),bz=bracket(P.zs,z);
    for(let c=0;c<8;c++){const ix=bx[0]+(c&1),iy=by[0]+((c>>1)&1),iz=bz[0]+((c>>2)&1),w=((c&1)?bx[1]:1-bx[1])*(((c>>1)&1)?by[1]:1-by[1])*(((c>>2)&1)?bz[1]:1-bz[1]);
      if(w<=0)continue;const o=((iy*nz+iz)*nx+ix)*18;for(let k=0;k<18;k++){probeOut[k]+=P.a[o+k]*w;probeOut[18+k]+=P.b[o+k]*w;}}
    return probeOut;
  }
  function ambInto(arr,x,y,z){const p=probe(x,y,z),h=L.uHouse.value,s=L.uScreen.value;
    for(let f=0;f<6;f++)arr[f].set(p[f*3]*h.x+p[18+f*3]*s.x,p[f*3+1]*h.y+p[18+f*3+1]*s.y,p[f*3+2]*h.z+p[18+f*3+2]*s.z);}

  // ---- people: photo cut-outs, five views each, relit by the probes and given real depth
  const people=new Map();
  const cardVS=`
    uniform vec2 uCell; uniform float uShift; varying vec2 vUv; varying float vZ; varying vec3 vRight; varying vec3 vFwd; varying vec3 vW;
    void main(){ float u=uCell.y>0.5?1.0-uv.x:uv.x; vUv=vec2((uCell.x+u)/5.0,uv.y);
      vec4 w=modelMatrix*vec4(position+vec3(uShift,0.0,0.0),1.0); vW=w.xyz; vec4 mv=viewMatrix*w; vZ=-mv.z;
      vRight=normalize(mat3(modelMatrix)*vec3(1.0,0.0,0.0)); vFwd=normalize(mat3(modelMatrix)*vec3(0.0,0.0,1.0)); gl_Position=projectionMatrix*mv; }`;
  const cardFS=`
    uniform sampler2D tCol,tAux; uniform vec2 uCell,uTx; uniform float uRelief,uNk,uG0,uFade,uGain,uNear,uFar,uFoot; uniform vec3 uFogCol; uniform float uFogD;
    varying vec2 vUv; varying float vZ; varying vec3 vRight; varying vec3 vFwd; varying vec3 vW;
    ${AMB} ${LIGHTFN}
    void main(){ vec4 x=texture2D(tAux,vUv); float al=x.r; if(al<0.06) discard;
      float rx=texture2D(tAux,vUv+vec2(uTx.x,0.0)).g-texture2D(tAux,vUv-vec2(uTx.x,0.0)).g;
      float ry=texture2D(tAux,vUv+vec2(0.0,uTx.y)).g-texture2D(tAux,vUv-vec2(0.0,uTx.y)).g;
      if(uCell.y>0.5) rx=-rx;
      vec3 nl=normalize(vec3(-rx*uNk,-ry*uNk,1.0));
      vec3 n=normalize(nl.x*vRight+nl.y*vec3(0.0,1.0,0.0)+nl.z*vFwd);
      float rl=(x.g-uG0)*uRelief; vec3 p=vW+vFwd*rl;
      vec3 irr=ambient(n)*(0.6+0.4*smoothstep(0.0,0.4,vW.y-uFoot))+movable(p,n);
      vec3 col=pow(texture2D(tCol,vUv).rgb,vec3(2.2))*uGain*irr;
      float z=max(vZ-rl,0.1);
      col=mix(uFogCol,col,exp(-z*uFogD));
      gl_FragDepthEXT=uFar*(1.0-uNear/z)/(uFar-uNear);
      gl_FragColor=vec4(col,al*uFade); }`;
  function makePerson(id,meta){
    const u={tCol:{value:white},tAux:{value:white},uCell:{value:new T.Vector2(0,0)},uTx:{value:new T.Vector2(.0012,.002)},uRelief:{value:meta.relief||.3},uNk:{value:meta.nk||7},uG0:{value:meta.g0||.5},uShift:{value:0},uFade:{value:1},uGain:{value:1.6},uFoot:{value:0},
      uNear:U.uNear,uFar:U.uFar,uFogCol:L.uFogCol,uFogD:L.uFogD,uLPos:L.uLPos,uLCol:L.uLCol,uAmb:{value:[0,1,2,3,4,5].map(()=>V3(0,0,0))}};
    let n=0;const o={id,meta,u,ready:false,x:0,y:0,z:0,rot:0},ok=()=>{if(++n===2)o.ready=true;};
    u.tCol.value=loader.load(meta.img,ok);u.tCol.value.anisotropy=maxAniso;
    u.tAux.value=loader.load(meta.aux,t=>{u.uTx.value.set(2.5/t.image.width,2.5/t.image.height);ok();});u.tAux.value.generateMipmaps=false;u.tAux.value.minFilter=T.LinearFilter;
    const g=new T.PlaneGeometry(meta.w,meta.h);g.translate(0,meta.h/2,0);
    o.mesh=new T.Mesh(g,new T.ShaderMaterial({vertexShader:cardVS,fragmentShader:cardFS,uniforms:u,transparent:true,depthWrite:true,extensions:{fragDepth:true}}));
    o.mesh.frustumCulled=false;o.mesh.visible=false;scene.add(o.mesh);people.set(id,o);return o;
  }
  // ---- props
  const props=new Map();
  const dynMat=def=>new T.ShaderMaterial({vertexShader:dynVS,fragmentShader:dynFS,uniforms:Object.assign(surfaceUniforms(def),{uAmb:{value:[0,1,2,3,4,5].map(()=>V3(0,0,0))}})});
  const TUBE=[9,6.6,4.3];
  function makeProp(id,type){
    const g=new T.Group(),mats=[];let lamp=null;
    const part=(geo,m,x,y,z)=>{const me=new T.Mesh(geo,m);me.position.set(x||0,y||0,z||0);g.add(me);return me;};
    if(type==='tube'){const metal=dynMat(PROPMATS.frame);mats.push(metal);
      part(new T.CylinderGeometry(.012,.012,1.9,8),metal,0,.95,0);part(new T.CylinderGeometry(.16,.2,.03,16),metal,0,.015,0);
      lamp=lampMat(TUBE,.02,'A');part(new T.CylinderGeometry(.02,.02,1.15,10),lamp,.045,1.25,0);part(new T.BoxGeometry(.05,.04,.03),metal,.03,1.84,0);part(new T.BoxGeometry(.05,.04,.03),metal,.03,.66,0);}
    else if(type==='case'){const wood=dynMat(PROPMATS.wood),edge=dynMat(PROPMATS.metal);mats.push(wood,edge);
      part(new T.BoxGeometry(.8,.5,.5),wood,0,.27,0);part(new T.BoxGeometry(.82,.03,.52),edge,0,.52,0);part(new T.BoxGeometry(.82,.03,.52),edge,0,.03,0);
      [[-.36,-.2],[.36,-.2],[-.36,.2],[.36,.2]].forEach(w=>part(new T.CylinderGeometry(.03,.03,.02,10),edge,w[0],.01,w[1]));}
    else{const metal=dynMat(PROPMATS.metal),rope=dynMat(PROPMATS.rope);mats.push(metal,rope);
      [-.6,.6].forEach(x=>{part(new T.CylinderGeometry(.022,.022,.92,12),metal,x,.48,0);part(new T.CylinderGeometry(.15,.16,.025,20),metal,x,.0125,0);part(new T.SphereGeometry(.04,12,10),metal,x,.96,0);});
      const pts=[];for(let i=0;i<=16;i++){const t=i/16;pts.push(V3(lerp(-.6,.6,t),.9-.14*Math.sin(Math.PI*t),0));}
      part(new T.TubeGeometry(new T.CatmullRomCurve3(pts),24,.016,8,false),rope);}
    scene.add(g);g.visible=false;g.traverse(m=>{if(m.isMesh)m.frustumCulled=false;});
    const o={id,type,g,mats,lamp,x:0,y:0,z:0,rot:0};props.set(id,o);return o;
  }

  // ---- passes
  const VS='varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.0,1.0); }';
  const mk=(fs,u)=>new T.ShaderMaterial({vertexShader:VS,fragmentShader:fs,uniforms:u,depthTest:false,depthWrite:false});
  const COC=`
    uniform sampler2D tColor; uniform sampler2D tDepth; uniform float uNear,uFar,uFocus,uA,uMaxCoc,uEdge,uAspect;
    ${LINZ}
    float cocAt(vec2 uv){ float z=linZ(texture2D(tDepth,uv).x); float c=uA*(z-uFocus)/z; vec2 q=(uv-0.5)*vec2(uAspect,1.0); float e=uEdge*dot(q,q)*step(0.01,uA); return (c<0.0?-1.0:1.0)*min(abs(c)+e,uMaxCoc); }`;
  const HASH='float hash12(vec2 p){ vec3 p3=fract(vec3(p.xyx)*0.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }';
  const tScene={value:null};
  const gatherMat=mk(`
    varying vec2 vUv; uniform vec2 uTexel,uAniso; uniform float uRS;
    ${COC} ${HASH}
    void main(){
      float cc=cocAt(vUv); float cs=abs(cc);
      vec3 col=texture2D(tColor,vUv).rgb; float tot=1.0; float ca=cs;
      float rn=hash12(gl_FragCoord.xy)*6.2831853; float radius=uRS;
      for(int i=0;i<200;i++){
        if(radius>uMaxCoc) break;
        float ang=float(i)*2.39996323+rn;
        vec2 tc=vUv+vec2(cos(ang),sin(ang))*radius*uAniso*uTexel;
        float sc=cocAt(tc); float ss=abs(sc);
        if(sc>cc) ss=min(ss,cs*2.0);
        float m=smoothstep(radius-uRS*0.6,radius+uRS*0.6,ss);
        col+=mix(col/tot,min(texture2D(tColor,tc).rgb,vec3(40.0)),m); ca+=mix(ca/tot,ss,m); tot+=1.0;
        radius+=uRS/radius;
      }
      gl_FragColor=vec4(col/tot,ca/tot/uMaxCoc);
    }`,Object.assign({tColor:tScene},pick('tDepth','uNear','uFar','uFocus','uA','uMaxCoc','uEdge','uAspect','uTexel','uAniso','uRS')));
  const tHalf={value:null};
  const combMat=mk(`
    varying vec2 vUv; uniform sampler2D tHalf;
    ${COC}
    void main(){ vec4 b=texture2D(tHalf,vUv); float cs=abs(cocAt(vUv)); float f=smoothstep(0.6,2.6,max(cs,b.a*uMaxCoc)); gl_FragColor=vec4(mix(texture2D(tColor,vUv).rgb,b.rgb,f),1.0); }`,
    Object.assign({tColor:tScene,tHalf},pick('tDepth','uNear','uFar','uFocus','uA','uMaxCoc','uEdge','uAspect')));
  const tComb={value:null};
  const brightMat=mk(`
    varying vec2 vUv; uniform sampler2D tSrc; uniform vec2 uTexel;
    void main(){ vec3 c=texture2D(tSrc,vUv+uTexel*vec2(-1.0,-1.0)).rgb+texture2D(tSrc,vUv+uTexel*vec2(1.0,-1.0)).rgb+texture2D(tSrc,vUv+uTexel*vec2(-1.0,1.0)).rgb+texture2D(tSrc,vUv+uTexel*vec2(1.0,1.0)).rgb; c*=0.25;
      float l=max(c.r,max(c.g,c.b)); gl_FragColor=vec4(min(c*max(l-1.0,0.0)/max(l,1e-4),vec3(24.0)),1.0); }`,{tSrc:tComb,uTexel:U.uTexel});
  const blurU={tSrc:{value:null},uDir:{value:new T.Vector2()}};
  const blurMat=mk(`
    varying vec2 vUv; uniform sampler2D tSrc; uniform vec2 uDir;
    void main(){ vec3 c=texture2D(tSrc,vUv).rgb*0.227027;
      c+=(texture2D(tSrc,vUv+uDir*1.3846).rgb+texture2D(tSrc,vUv-uDir*1.3846).rgb)*0.316216;
      c+=(texture2D(tSrc,vUv+uDir*3.2308).rgb+texture2D(tSrc,vUv-uDir*3.2308).rgb)*0.070270;
      gl_FragColor=vec4(c,1.0); }`,blurU);
  const FU={tComb,tGlow:{value:null},tWide:{value:null},uRes:U.uRes,uAspect:U.uAspect,uTime:{value:0},uK:{value:0},uKx:{value:1},uCA:{value:0},uVig:{value:.2},uExp:{value:1},
    uBloom:{value:.3},uHal:{value:0},uVeil:{value:0},uGrain:{value:.02},uGsize:{value:1},uSoft:{value:.5},uBlack:{value:0},uSat:{value:1},uBleach:{value:0},uFlick:{value:0},
    uSlope:{value:new T.Vector3(1,1,1)},uOffset:{value:new T.Vector3()},uPower:{value:new T.Vector3(1,1,1)},uTint:{value:new T.Vector3(1,1,1)},uMotion:{value:new T.Vector2()},uWeave:{value:new T.Vector2()}};
  const finalMat=mk(`
    varying vec2 vUv; uniform sampler2D tComb,tGlow,tWide; uniform vec2 uRes,uMotion,uWeave;
    uniform float uAspect,uTime,uK,uKx,uCA,uVig,uExp,uBloom,uHal,uVeil,uGrain,uGsize,uSoft,uBlack,uSat,uBleach,uFlick;
    uniform vec3 uSlope,uOffset,uPower,uTint;
    ${HASH}
    float vnoise(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.0-2.0*f); return mix(mix(hash12(i),hash12(i+vec2(1.0,0.0)),f.x),mix(hash12(i+vec2(0.0,1.0)),hash12(i+vec2(1.0,1.0)),f.x),f.y); }
    vec2 lens(vec2 uv,float s){ vec2 p=(uv-0.5)*2.0; p.x*=uAspect; p/=sqrt(uAspect*uAspect+1.0); float r2=p.x*p.x*uKx+p.y*p.y; float rm=(uAspect*uAspect*uKx+1.0)/(uAspect*uAspect+1.0); return 0.5+(uv-0.5)*((1.0+uK*r2)/(1.0+uK*rm))*s; }
    vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0); }
    void main(){
      vec2 uv=vUv+uWeave; vec2 p=(uv-0.5)*2.0; p.x*=uAspect; p/=sqrt(uAspect*uAspect+1.0); float r2=dot(p,p);
      vec2 c0=lens(uv,1.0); vec3 col;
      if(abs(uMotion.x)>0.0005){ col=vec3(0.0); for(int i=0;i<12;i++){ float t=float(i)/11.0-0.5; col+=texture2D(tComb,c0+uMotion*t).rgb; } col/=12.0; }
      else{ float ca=uCA*r2*0.006; vec2 px=uSoft/uRes;
        vec3 a=vec3(texture2D(tComb,lens(uv,1.0+ca)).r,texture2D(tComb,c0).g,texture2D(tComb,lens(uv,1.0-ca)).b);
        vec3 b=texture2D(tComb,c0+px).rgb+texture2D(tComb,c0-px).rgb+texture2D(tComb,c0+px*vec2(1.0,-1.0)).rgb+texture2D(tComb,c0+px*vec2(-1.0,1.0)).rgb;
        col=a*0.5+b*0.125; }
      vec3 glow=texture2D(tGlow,c0).rgb; vec3 wide=texture2D(tWide,c0).rgb;
      col+=glow*uBloom+wide*uBloom*0.7+wide*uHal*vec3(1.0,0.3,0.1);
      col+=uVeil*(vec3(0.012,0.014,0.018)+texture2D(tWide,vec2(0.5)).rgb*0.6+wide*0.5);
      col*=uExp*(1.0+uFlick)/pow(1.0+uVig*r2,2.0); col*=uTint;
      col=aces(col);
      col=pow(max(col*uSlope+uOffset,0.0),uPower);
      float l=dot(col,vec3(0.2126,0.7152,0.0722)); col=mix(vec3(l),col,uSat);
      vec3 bb=mix(2.0*col*l,1.0-2.0*(1.0-col)*(1.0-l),step(0.5,l)); col=mix(col,bb,uBleach);
      col=pow(clamp(col,0.0,1.0),vec3(1.0/2.2));
      vec2 gp=gl_FragCoord.xy/uGsize; float sd=floor(uTime*24.0);
      float g=vnoise(gp+sd*vec2(12.9,78.2))+0.5*vnoise(gp*2.3+sd*vec2(39.3,11.1))-0.75;
      col+=g*2.2*uGrain*(1.15-dot(col,vec3(0.3,0.6,0.1))*0.7);
      col*=1.0-uBlack;
      gl_FragColor=vec4(col,1.0);
    }`,FU);
  const quadScene=new T.Scene(),ortho=new T.OrthographicCamera(-1,1,1,-1,0,1),quad=new T.Mesh(new T.PlaneGeometry(2,2),blurMat);quad.frustumCulled=false;quadScene.add(quad);
  const rt={};let W=0,H=0;
  function resize(w,h){
    for(const k in rt){if(rt[k].depthTexture)rt[k].depthTexture.dispose();rt[k].dispose();}
    renderer.setSize(w,h,false);
    const o={minFilter:T.LinearFilter,magFilter:T.LinearFilter,format:T.RGBAFormat,type:TYPE,depthBuffer:false,stencilBuffer:false};
    rt.scene=new T.WebGLRenderTarget(w,h,Object.assign({},o,{depthBuffer:true}));rt.scene.depthTexture=new T.DepthTexture(w,h);rt.scene.depthTexture.type=T.UnsignedIntType;
    const hw=Math.max(2,w>>1),hh=Math.max(2,h>>1),qw=Math.max(2,w>>2),qh=Math.max(2,h>>2);
    rt.half=new T.WebGLRenderTarget(hw,hh,o);rt.comb=new T.WebGLRenderTarget(w,h,o);
    rt.qa=new T.WebGLRenderTarget(qw,qh,o);rt.qb=new T.WebGLRenderTarget(qw,qh,o);rt.glow=new T.WebGLRenderTarget(qw,qh,o);rt.wide=new T.WebGLRenderTarget(qw,qh,o);
    W=w;H=h;api.W=w;api.H=h;
    tScene.value=rt.scene.texture;U.tDepth.value=rt.scene.depthTexture;tHalf.value=rt.half.texture;tComb.value=rt.comb.texture;FU.tGlow.value=rt.glow.texture;FU.tWide.value=rt.wide.texture;
    U.uRes.value.set(w,h);U.uTexel.value.set(1/w,1/h);
  }
  function pass(mat,target){quad.material=mat;renderer.setRenderTarget(target);renderer.render(quadScene,ortho);}
  function blur(src,dst,dx,dy,step){blurU.tSrc.value=src.texture;blurU.uDir.value.set(dx*step/src.width,dy*step/src.height);pass(blurMat,dst);}

  // ---- the film on the cinema screen: a few framings of one picture, cut like a film, and its light on the room follows
  const CUTS=[[.02,.2,.96,.56,7],[.3,.12,.42,.25,4.5],[.52,.34,.46,.27,5.5],[.1,.3,.6,.35,6]];
  function filmAvg(c){if(!film.px)return[.35,.4,.5];const w=64,h=36;let s=[0,0,0],n=0;
    for(let y=Math.floor(c[1]*h);y<Math.min(h,Math.ceil((c[1]+c[3])*h));y++)for(let x=Math.floor(c[0]*w);x<Math.min(w,Math.ceil((c[0]+c[2])*w));x++){const i=((h-1-y)*w+x)*4;for(let k=0;k<3;k++)s[k]+=Math.pow(film.px[i+k]/255,2.2);n++;}
    return s.map(v=>v/Math.max(n,1));}
  function stepFilm(dt,still){
    if(!still)film.t+=dt;let c=CUTS[film.shot];
    if(film.t>c[4]){film.t=0;film.shot=(film.shot+1)%CUTS.length;c=CUTS[film.shot];film.avg=filmAvg(c);}
    const k=film.t/c[4],z=1-.05*k;film.crop.set(c[0]+c[2]*(1-z)/2+.01*k,c[1]+c[3]*(1-z)/2,c[2]*z,c[3]*z);
  }
  function loadFilm(){if(film.tex)return;
    film.tex=loader.load('film.jpg',t=>{try{const c=document.createElement('canvas');c.width=64;c.height=36;const x=c.getContext('2d');x.drawImage(t.image,0,0,64,36);film.px=x.getImageData(0,0,64,36).data;film.avg=filmAvg(CUTS[0]);}catch(e){}});
    film.tex.minFilter=T.LinearFilter;film.tex.generateMipmaps=false;screenU.tFilm.value=film.tex;}
  const files={};
  // set files travel as text inside a script (artifacts serve scripts, not raw binaries); each is fetched once
  function fetchSet(s,cb){
    if(files[s.id]){cb(files[s.id]);return;}
    const sc=document.createElement('script');sc.src=s.file;
    sc.onload=()=>{try{const t=atob(window.OPEN_GATE_SET||window.OPEN_GATE_HALL||''),u=new Uint8Array(t.length);for(let i=0;i<t.length;i++)u[i]=t.charCodeAt(i);window.OPEN_GATE_SET=window.OPEN_GATE_HALL=null;files[s.id]=u.buffer;cb(u.buffer);}catch(e){cb(null,e);}sc.remove();};
    sc.onerror=e=>{cb(null,e);sc.remove();};document.head.appendChild(sc);
  }
  const v3=new T.Vector3(),ray=new T.Raycaster(),v2=new T.Vector2();
  const api={W:0,H:0,resize,ready:false,cam,
    // switch to a location: {id, file | field:true, sky:{tex,u,sun,disc}, fog, height}
    setLocation(s,cb){
      api.ready=false;spec=s;
      const done=(ok,e)=>{if(spec!==s)return;if(!ok&&window.console)console.warn('Location unavailable',s.id,e);api.ready=!!ok;cb(!!ok);};
      const go=buf=>{if(spec!==s)return;try{clearSet();L.uFogD.value=s.fog==null?.012:s.fog;applySky(s);if(s.field)buildField(s);else{buildFile(buf,s);if(hasFilm)loadFilm();}flushSprites();done(true);}catch(e){done(false,e);}};
      if(s.field)go(null);else fetchSet(s,(buf,e)=>{if(buf)go(buf);else done(false,e);});
    },
    // who and what is on the floor. people: [{id,who,pose,x,y,z,rot}], props: [{id,type,x,y,z,rot}], META: sprite sheets by name
    sync(pl,pr,META){
      const seen=new Set();pl.forEach(p=>{seen.add(p.id);const mt=(p.pose&&META[p.who][p.pose])||META[p.who];let o=people.get(p.id);if(o&&o.meta!==mt){scene.remove(o.mesh);people.delete(p.id);o=null;}if(!o)o=makePerson(p.id,mt);o.x=p.x;o.y=p.y||0;o.z=p.z;o.rot=p.rot;o.mesh.position.set(p.x,o.y,p.z);o.u.uFoot.value=o.y;});
      people.forEach((o,id)=>{if(!seen.has(id)){scene.remove(o.mesh);people.delete(id);}});
      const seen2=new Set();pr.forEach(p=>{seen2.add(p.id);let o=props.get(p.id);if(o&&o.type!==p.type){scene.remove(o.g);props.delete(p.id);o=null;}if(!o)o=makeProp(p.id,p.type);o.x=p.x;o.y=p.y||0;o.z=p.z;o.rot=p.rot;o.g.position.set(p.x,o.y,p.z);o.g.rotation.y=p.rot;o.g.visible=true;});
      props.forEach((o,id)=>{if(!seen2.has(id)){scene.remove(o.g);props.delete(id);}});
      let i=0;const blobs=L.uBlob.value,flat=!(spec&&spec.height);
      people.forEach(o=>{if(i<6&&(o.y<.1||!flat))blobs[i++].set(o.x,o.z,.3,.55);});props.forEach(o=>{if(i<6&&(o.y<.1||!flat))blobs[i++].set(o.x,o.z,o.type==='tube'?.2:.45,.5);});for(;i<6;i++)blobs[i].set(0,0,1,0);
    },
    setCam(pos,q,vfov){cam.aspect=W/H;cam.fov=vfov*180/Math.PI;cam.updateProjectionMatrix();cam.position.set(pos[0],pos[1],pos[2]);cam.quaternion.set(q[0],q[1],q[2],q[3]);cam.updateMatrixWorld(true);},
    // what a tap lands on: a person, or a point of the place
    pick(nx,ny){v2.set(nx,ny);ray.setFromCamera(v2,cam);let best={who:null,z:1e4};
      const hits=ray.intersectObjects(pickables,false);if(hits.length){v3.copy(hits[0].point).applyMatrix4(cam.matrixWorldInverse);best.z=Math.max(.2,-v3.z);}
      people.forEach(o=>{const m=o.meta,d=ray.ray.direction,or=ray.ray.origin;
        v3.set(o.x-or.x,0,o.z-or.z);const t=(v3.x*d.x+v3.z*d.z)/Math.max(d.x*d.x+d.z*d.z,1e-6);if(t<=0)return;
        const px=or.x+d.x*t,py=or.y+d.y*t-o.y,pz=or.z+d.z*t;if(py<0||py>m.h*.98||Math.hypot(px-o.x,pz-o.z)>m.w*.36)return;
        v3.set(px,py+o.y,pz).applyMatrix4(cam.matrixWorldInverse);const z=-v3.z;if(z>0&&z<best.z)best={who:o.id,z};});
      return best;},
    // P: the lens, plus the light: a (layer A gain), b (layer B gain), tint (layer B colour), lamp [A,B], sky gain, film (0 or 1)
    render(P){
      U.uFocus.value=P.focus;U.uA.value=P.uA;U.uMaxCoc.value=P.maxCoc;U.uMaxSprite.value=P.maxSprite;U.uEdge.value=P.edge;U.uAspect.value=W/H;U.uAniso.value.set(P.aniso,1);
      U.uRS.value=P.rs;U.uPxPerUnit.value=P.pxPerUnit;U.uCat.value=P.cat;U.uBlades.value=P.blades;U.uPoly.value=P.poly;U.uRing.value=P.ring;U.uLoca.value=P.loca;
      U.uStreak.value=P.streak;U.uStreakTint.value.set(P.st[0],P.st[1],P.st[2]);
      FU.uTime.value=P.time;FU.uK.value=P.K;FU.uKx.value=P.Kx;FU.uCA.value=P.CA;FU.uVig.value=P.vig;FU.uExp.value=P.exp;FU.uBloom.value=P.bloom;FU.uHal.value=P.hal;FU.uVeil.value=P.veil;
      FU.uGrain.value=P.grain;FU.uGsize.value=P.gsize;FU.uSoft.value=P.soft;FU.uBlack.value=P.black;FU.uSat.value=P.sat;FU.uBleach.value=P.bleach;FU.uFlick.value=P.flick;
      FU.uSlope.value.fromArray(P.slope);FU.uOffset.value.fromArray(P.offset);FU.uPower.value.fromArray(P.power);FU.uTint.value.fromArray(P.tint);FU.uMotion.value.set(P.motion,0);FU.uWeave.value.set(P.weave[0],P.weave[1]);
      L.uTime.value=P.still?0:P.time;
      // light: layer A as it is; layer B takes the colour of its source (the film's picture in the hall, the hour elsewhere)
      let bt=P.tint2;
      if(hasFilm){stepFilm(P.dt||0,P.still);const fl=1+(P.still?0:.05*Math.sin(P.time*31)+.035*Math.sin(P.time*12.7+1)),a=film.avg;bt=[(a[0]*.8+.03)*fl*3.2,(a[1]*.8+.03)*fl*3.2,(a[2]*.8+.03)*fl*3.2];screenU.uGain.value=P.b*fl*1.5;}
      L.uHouse.value.set(P.a,P.a,P.a);L.uScreen.value.set(bt[0]*P.b,bt[1]*P.b,bt[2]*P.b);U.uLamp.value.set(P.lamp[0],P.lamp[1]);
      L.uSkyGain.value.set(P.sky[0],P.sky[1],P.sky[2]);
      const s=L.uScreen.value,f=P.fogc;L.uFogCol.value.set(f[0]*P.a+f[1]*s.x+f[2]*P.sky[0],f[0]*P.a+f[1]*s.y+f[2]*P.sky[1],f[0]*P.a+f[1]*s.z+f[2]*P.sky[2]);
      // people face the lens and show the nearest of their five views; props carry their own light
      let li=0;const lp=L.uLPos.value,lc=L.uLCol.value;let ns=nStrips;
      props.forEach(o=>{o.mats.forEach(m=>ambInto(m.uniforms.uAmb.value,o.x,o.y+.9,o.z));
        if(o.type==='tube'){const c=Math.cos(o.rot),sn=Math.sin(o.rot),x=o.x+.045*c,z=o.z-.045*sn;
          if(li<2){lp[li].set(x+.12*c,o.y+1.25,z-.12*sn);lc[li].set(TUBE[0]*.12,TUBE[1]*.12,TUBE[2]*.12);li++;}
          if(ns<MAXS)setStrip(ns++,[x,o.y+.68,z],[x,o.y+1.82,z],TUBE,.02,'A');}});
      for(;li<2;li++){lp[li].set(0,-50,0);lc[li].set(0,0,0);}
      if(ns!==lineG.instanceCount||props.size){lineG.instanceCount=ns;lA.a.needsUpdate=lA.b.needsUpdate=lA.c.needsUpdate=lA.r.needsUpdate=true;}
      people.forEach(o=>{const m=o.mesh;m.visible=o.ready&&P.cards>.01;if(!m.visible)return;
        const dx=cam.position.x-o.x,dz=cam.position.z-o.z,ya=Math.atan2(dx,dz);m.rotation.y=ya;
        let th=ya-o.rot;th=Math.atan2(Math.sin(th),Math.cos(th));        // where the lens is, around the person: 0 in front, + toward their left
        const idx=clamp(Math.round(Math.abs(th)/(Math.PI/4)),0,4);
        const mir=(th>=0?1:-1)===o.meta.side?0:1,ax=o.meta.ax;o.u.uCell.value.set(idx,mir);o.u.uShift.value=ax?(mir?ax[idx]-.5:.5-ax[idx])*o.meta.w:0;o.u.uFade.value=P.cards;
        ambInto(o.u.uAmb.value,o.x,o.y+1.2,o.z);});
      bokeh.visible=P.uA>.01;streaks.visible=P.streak>.01&&P.uA>.01;bars.visible=P.uA>.01;
      renderer.setRenderTarget(rt.scene);renderer.render(scene,cam);
      pass(gatherMat,rt.half);
      pass(combMat,rt.comb);
      renderer.autoClear=false;renderer.render(spriteScene,cam);renderer.autoClear=true;
      pass(brightMat,rt.qa);
      blur(rt.qa,rt.qb,1,0,1);blur(rt.qb,rt.glow,0,1,1);
      blur(rt.glow,rt.qb,1,0,3);blur(rt.qb,rt.wide,0,1,3);
      blur(rt.wide,rt.qb,1,0,7);blur(rt.qb,rt.wide,0,1,7);
      pass(finalMat,null);
    }};
  return api;
  }catch(e){if(window.console)console.warn('Viewfinder unavailable',e);return null;}
})();
if(!GL)$('#nogl').hidden=false;
