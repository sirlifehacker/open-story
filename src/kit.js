/* ---------- the kit ---------- */
const BODIES=[
 {id:'alexa35',name:'ARRI Alexa 35',fmt:'Super 35 digital',w:27.99,h:19.22,film:false,grain:.016,gsize:1,hal:0,weave:0,soft:0,
  text:'Shot on ARRI Alexa 35, Super 35 digital: wide latitude, highlights that roll off gently instead of clipping, natural skin, clean shadows with fine texture.'},
 {id:'alexa65',name:'ARRI Alexa 65',fmt:'65mm digital',w:54.12,h:25.58,film:false,grain:.01,gsize:.9,hal:0,weave:0,soft:0,
  text:'Shot on ARRI Alexa 65, large-format digital: a wide field of view and shallow focus at the same time, very smooth tonal gradation, faces that feel rounded and close even in wide frames.'},
 {id:'venice2',name:'Sony Venice 2',fmt:'Full-frame digital',w:35.9,h:24,film:false,grain:.012,gsize:.9,hal:0,weave:0,soft:0,
  text:'Shot on Sony Venice 2, full-frame digital: a clean low-light image, deep clean shadows, neutral accurate color, crisp detail.'},
 {id:'film35',name:'Arricam LT',fmt:'35mm film, 500T',w:24.89,h:18.66,film:true,grain:.055,gsize:1.5,hal:.5,weave:.0005,soft:.25,
  text:'Shot on 35mm film, Kodak Vision3 500T, in an Arricam LT: organic grain, red-orange halation around bright lamps, rich color in the shadows, highlights that glow instead of clipping.'},
 {id:'s16',name:'Arriflex 416',fmt:'Super 16 film, 500T',w:12.52,h:7.41,film:true,grain:.11,gsize:2.2,hal:.7,weave:.0012,soft:.7,
  text:'Shot on Super 16 film, Kodak Vision3 500T, in an Arriflex 416: coarse lively grain, softer detail, deeper depth of field, a faintly unsteady gate.'},
 {id:'imax',name:'IMAX 15/70',fmt:'15-perf 65mm film',w:70.41,h:52.63,film:true,grain:.02,gsize:1,hal:.3,weave:.0002,soft:0,
  text:'Shot on 15-perf 65mm IMAX film: an enormous negative, extreme clarity and detail, almost no visible grain, very shallow focus on anything close.'}
];
const GLASS=[
 {id:'cseries',name:'Panavision C-Series',tag:'2× anamorphic',tmin:2.3,sq:2,focals:[35,40,50,75,100],glyph:'oval',shape:'tall oval',
  dist:.085,vig:.4,ca:.3,edge:.75,bloom:.5,glow:.1,streak:1,st:[.25,.5,1],veil:.012,warm:.02,cat:.18,ring:.1,blades:11,poly:.1,loca:.25,soft:.35,
  text:'Panavision C-Series anamorphic glass: tall oval out-of-focus highlights, a blue horizontal streak across the frame wherever a lamp faces the lens, straight lines bending slightly toward the frame edges, soft corners.'},
 {id:'kowa',name:'Kowa Prominar',tag:'2× anamorphic',tmin:2.3,sq:2,focals:[40,50,75,100],glyph:'ovalwarm',shape:'tall oval',
  dist:.11,vig:.5,ca:.45,edge:1,bloom:.75,glow:.25,streak:.85,st:[1,.6,.22],veil:.03,warm:.05,cat:.28,ring:.2,blades:10,poly:.1,loca:.4,soft:.6,
  text:'Kowa Prominar anamorphic glass: low contrast and warm. Tall oval out-of-focus highlights, amber horizontal flares, veiled glowing highlights, soft imperfect edges.'},
 {id:'master',name:'ARRI Master Prime',tag:'spherical',tmin:1.3,sq:1,focals:[16,25,35,50,75,100,135],glyph:'round',shape:'round',
  dist:0,vig:.1,ca:0,edge:0,bloom:.22,glow:0,streak:0,st:[1,1,1],veil:0,warm:0,cat:.05,ring:0,blades:9,poly:.12,loca:0,soft:0,
  text:'ARRI Master Prime glass: clean and precise. Round out-of-focus highlights, no distortion, no flare unless a lamp faces the lens, even sharpness into the corners.'},
 {id:'cooke',name:'Cooke S4/i',tag:'spherical',tmin:2,sq:1,focals:[18,25,32,50,75,100,135],glyph:'soft',shape:'round',
  dist:.015,vig:.25,ca:.06,edge:.15,bloom:.45,glow:.1,streak:0,st:[1,1,1],veil:.008,warm:.045,cat:.2,ring:0,blades:8,poly:.1,loca:.1,soft:.25,
  text:'Cooke S4 glass: warm, gentle and flattering. Skin is smooth and rounded, focus falls off softly, highlights are round with soft edges.'},
 {id:'bspeed',name:'Zeiss Super Speed Mk I',tag:'spherical, 1970s',tmin:1.4,sq:1,focals:[18,25,35,50,85],glyph:'tri',shape:'triangular',
  dist:.02,vig:.38,ca:.2,edge:.35,bloom:.4,glow:.7,streak:0,st:[1,1,1],veil:.02,warm:.01,cat:.2,ring:.15,blades:3,poly:1,loca:.35,soft:.35,
  text:null},
 {id:'k35',name:'Canon K35',tag:'spherical, 1970s',tmin:1.4,sq:1,focals:[18,24,35,55,85],glyph:'glow',shape:'round',
  dist:.025,vig:.42,ca:.25,edge:.4,bloom:.8,glow:.8,streak:0,st:[1,1,1],veil:.04,warm:.085,cat:.32,ring:.3,blades:9,poly:.1,loca:.45,soft:.5,
  text:'Canon K35 glass: a warm vintage glow. Highlights bloom, contrast is gentle, flares wash softly across the frame, skin looks luminous.'},
 {id:'helios',name:'Helios 44-2',tag:'spherical, Soviet',tmin:2,sq:1,focals:[58],glyph:'swirl',shape:'swirling cat’s-eye',
  dist:.01,vig:.5,ca:.3,edge:.9,bloom:.5,glow:.4,streak:0,st:[1,1,1],veil:.025,warm:.03,cat:.95,ring:.55,blades:8,poly:.15,loca:.5,soft:.5,
  text:'Helios 44-2 58mm glass: a swirling background. Out-of-focus highlights turn into cat’s-eye shapes that circle the center of the frame; the center is sharp and the edges are soft.'},
 {id:'optimo',name:'Angénieux Optimo 24-290',tag:'zoom',tmin:2.8,sq:1,zoom:[24,290],focals:[24,35,50,75,100,150,200,290],glyph:'zoom',shape:'round',
  dist:.04,vig:.22,ca:.1,edge:.1,bloom:.35,glow:0,streak:0,st:[1,1,1],veil:.006,warm:.01,cat:.12,ring:0,blades:9,poly:.12,loca:.08,soft:.15,
  text:'Angénieux Optimo zoom glass: clean and consistent through the whole zoom range, round highlights, gentle contrast.'}
];
const RACK_AB='focus is pulled by hand from the subject to the figure behind; it goes a little too far and comes back';
const RACK_BA='focus is pulled by hand from the figure behind to the subject; it goes a little too far and comes back';
const VERT='a dolly zoom: the camera moves in while the lens zooms out, so the subject stays the same size and the background stretches away';
const CRASH='a fast crash zoom into a tight close-up that ends with a small bounce';
const MV={
 push:{label:'Push in',dur:1,sh:'the operator walks toward the subject at one constant pace and stops short, a beat late',st:'the camera travels toward the subject on a dolly at one constant speed'},
 pull:{label:'Pull out',dur:1,sh:'the operator walks backward away from the subject at one constant pace, giving ground',st:'the dolly pulls straight back at one constant speed and the space opens up'},
 truckL:{label:'Truck left',dur:1,sh:'the operator sidesteps to the left, parallel to the subject, and foreground objects cross the frame',st:'the dolly tracks left, parallel to the subject, and foreground objects cross the frame'},
 truckR:{label:'Truck right',dur:1,sh:'the operator sidesteps to the right, parallel to the subject, and foreground objects cross the frame',st:'the dolly tracks right, parallel to the subject, and foreground objects cross the frame'},
 arcL:{label:'Arc left',dur:1.15,sh:'the operator circles to the left around the subject with uneven steps, keeping them in frame',st:'the camera arcs left around the subject on curved track, keeping them in frame'},
 arcR:{label:'Arc right',dur:1.15,sh:'the operator circles to the right around the subject with uneven steps, keeping them in frame',st:'the camera arcs right around the subject on curved track, keeping them in frame'},
 craneUp:{label:'Crane up',dur:1.1,sh:'the camera rises above head height, tipping down to keep the subject',st:'the camera cranes up above head height, tipping down to keep the subject'},
 craneDn:{label:'Crane down',dur:1.1,sh:'the operator sinks to a crouch until the lens is at hip height, looking up',st:'the camera lowers to hip height, looking up'},
 tiltUp:{label:'Tilt up',dur:.8,sh:'the operator tilts up from the subject to the lights above',st:'the head tilts up from the subject to the lights above'},
 whip:{label:'Whip pan',secs:.42,sh:'a whip pan to the right: the frame smears with motion blur, lands a little past the mark and corrects',st:'a whip pan to the right: the frame smears with motion blur and lands on the mark'},
 rack:{label:'Rack focus',secs:1.1,sh:RACK_AB,st:RACK_AB},
 crash:{label:'Crash zoom',secs:.32,zoom:true,sh:CRASH,st:CRASH},
 vertigo:{label:'Dolly zoom',dur:1.2,zoom:true,sh:VERT,st:VERT}
};
const MOVE_ORDER=['push','pull','truckL','truckR','arcL','arcR','craneUp','craneDn','tiltUp','whip','rack','crash','vertigo'];
const GENRES={
 general:{label:'General',energy:1,tempo:2.6,text:''},
 action:{label:'Action',energy:1.9,tempo:1.5,text:'Action grammar: the operator chases the movement and arrives a beat late; reframes are hard and fast, with motion blur on anything quick.'},
 drama:{label:'Drama',energy:.8,tempo:3.4,text:'Drama grammar: the camera waits. It moves only when the subject moves, and it gives a look or a breath time to land.'},
 horror:{label:'Horror',energy:.45,tempo:4.8,text:'Horror grammar: the frame is a little too far away and a little too patient. Empty dark space stays open behind the subject, and any approach is slower than walking pace.'},
 comedy:{label:'Comedy',energy:.6,tempo:2.3,text:'Comedy grammar: flat, frontal and wide enough to see the whole body. The camera stays out of the way and lets the timing play inside one frame.'},
 epic:{label:'Epic',energy:.5,tempo:4.2,text:'Epic grammar: scale first. The subject is small against the place, movements are slow and wide, and the horizon stays level.'}
};
const ERAS=[
 {y:1950,slope:[1.08,1,.94],offset:[0,0,0],power:[1.1,1.1,1.12],sat:1.45,grainMul:.6,grainAdd:.01,hal:.15,bloomMul:1,bleach:0,veil:0,weave:.0005,
  text:'1950s look: a three-strip Technicolor print. Saturated primaries, deep blacks, glowing skin, almost no visible grain.'},
 {y:1960,slope:[1.05,1,.92],offset:[.012,.01,.006],power:[.98,.98,1],sat:1.12,grainMul:1,grainAdd:.025,hal:.3,bloomMul:1.1,bleach:0,veil:.01,weave:.0005,
  text:'1960s look: an Eastmancolor print with soft pastel color, gentle contrast, light grain and slightly warm whites.'},
 {y:1970,slope:[1.04,.98,.84],offset:[.03,.028,.018],power:[.95,.96,1],sat:.78,grainMul:1,grainAdd:.05,hal:.6,bloomMul:1.25,bleach:0,veil:.03,weave:.0004,
  text:'1970s look: a pushed photochemical print. Muted earthy color, lifted smoky blacks, visible grain, warm halation around lamps, flares left in.'},
 {y:1980,slope:[1,.94,1.08],offset:[.02,.008,.035],power:[1,1.04,.96],sat:1.3,grainMul:1,grainAdd:.04,hal:.55,bloomMul:1.8,bleach:0,veil:.035,weave:.0002,
  text:'1980s look: high-speed stock behind diffusion. Magenta and blue in the shadows, blooming highlights, hazy backlight, visible grain.'},
 {y:1990,slope:[.96,1.02,1],offset:[0,.006,.008],power:[1.12,1.08,1.08],sat:.62,grainMul:1,grainAdd:.03,hal:.25,bloomMul:.9,bleach:.55,veil:0,weave:.0001,
  text:'1990s look: a bleach-bypass print. Silvery desaturated color, crushed blacks, cool green-blue shadows, hard contrast, fine grain.'},
 {y:2000,slope:[1.1,1,.9],offset:[-.004,.012,.03],power:[1.08,1.04,1],sat:1.12,grainMul:1,grainAdd:.012,hal:.1,bloomMul:1,bleach:0,veil:0,weave:0,
  text:'2000s look: a digital intermediate grade. Teal shadows against orange skin, crisp contrast, clean fine grain.'},
 {y:2010,slope:[1,1,1],offset:[.004,.004,.006],power:[.98,.98,.98],sat:.92,grainMul:.5,grainAdd:0,hal:0,bloomMul:.9,bleach:0,veil:0,weave:0,
  text:'2010s look: clean digital capture. Neutral accurate color, soft contrast, deep clean shadows, no visible grain.'},
 {y:2020,slope:[1.02,1,.97],offset:[.006,.006,.008],power:[1,1,1],sat:1,grainMul:1,grainAdd:.012,hal:.22,bloomMul:1.1,bleach:0,veil:.004,weave:0,
  text:'2020s look: large-format digital finished with a film print emulation. Soft highlight roll-off, gentle halation, restrained fine grain, natural color.'}
];
const ASPECTS=[[2.39,'2.39:1'],[1.85,'1.85:1'],[1.78,'16:9'],[1.43,'1.43:1'],[1.33,'4:3'],[0.5625,'9:16']];
const HOUSE='Light comes only from sources that exist in the scene; no direct flash. Haze from a real cause hangs in the air and gives the distance depth. Natural motion blur. The image is slightly soft, not digitally sharp.';
const TNAMES=['1','1.1','1.2','1.4','1.6','1.8','2','2.2','2.5','2.8','3.2','3.5','4','4.5','5','5.6','6.3','7.1','8','9','10','11','13','14','16','18','20','22'];

const PLAIN={alexa35:['Modern digital','Clean, wide latitude, gentle highlights.'],alexa65:['Large format','A wide view and shallow focus at once.'],venice2:['Low-light digital','Clean shadows, neutral color.'],
 film35:['35mm film','Grain, and red halation around lamps.'],s16:['16mm film','Coarse grain, softer, deeper focus.'],imax:['IMAX film','A huge negative. Extreme clarity.'],
 cseries:['Classic anamorphic','Tall oval lights and blue streaks.'],kowa:['Warm anamorphic','Amber flares, soft, low contrast.'],master:['Clean and sharp','No flaws. Round lights.'],cooke:['Soft and flattering','Warm and gentle on skin.'],
 bspeed:['Triangle bokeh','70s glow. Close the aperture for triangles.'],k35:['Vintage glow','Warm bloom and washed flares.'],helios:['Swirl','The background circles the center.'],optimo:['Zoom','24 to 290mm. Needed for zoom moves.']};
BODIES.forEach(b=>{b.plain=PLAIN[b.id][0];b.blurb=PLAIN[b.id][1];});GLASS.forEach(g=>{g.plain=PLAIN[g.id][0];g.blurb=PLAIN[g.id][1];});
const LOOKS=[
 {id:'ananight',name:'Anamorphic night',desc:'Oval lights and blue streaks.',body:'alexa35',glass:'cseries',t:2.3,era:2020},
 {id:'clean',name:'Clean modern',desc:'Sharp and neutral, nothing added.',body:'venice2',glass:'master',t:2,era:2010},
 {id:'grit70',name:'70s grit',desc:'Film grain, glow, muted color.',body:'film35',glass:'k35',t:1.4,era:1970},
 {id:'portrait',name:'Large-format portrait',desc:'Very shallow focus, gentle skin.',body:'alexa65',glass:'cooke',t:2,era:2020},
 {id:'swirl',name:'Swirl',desc:'The background spins around the subject.',body:'alexa35',glass:'helios',t:2,era:1970},
 {id:'doc16',name:'16mm documentary',desc:'Coarse grain, hard contrast.',body:'s16',glass:'bspeed',t:2.8,era:1990},
 {id:'neon80',name:'80s neon',desc:'Amber flares, bloom, magenta shadows.',body:'film35',glass:'kowa',t:2.3,era:1980},
 {id:'imax',name:'IMAX clarity',desc:'A huge crisp frame, teal and orange.',body:'imax',glass:'master',t:2.8,era:2000}
];

