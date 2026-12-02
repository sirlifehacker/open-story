/* ---------- sound ---------- */
let AC=null;
function snd(kind){if(!S.sound)return;try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();if(AC.state==='suspended')AC.resume();const t=AC.currentTime,o=AC.createOscillator(),g=AC.createGain(),th=kind==='thunk',f=th?150:3100;
  o.type=th?'triangle':'square';o.frequency.setValueAtTime(f,t);o.frequency.exponentialRampToValueAtTime(f*.5,t+.03);g.gain.setValueAtTime(th?.13:.03,t);g.gain.exponentialRampToValueAtTime(.0001,t+(th?.1:.02));o.connect(g);g.connect(AC.destination);o.start(t);o.stop(t+.12);}catch(e){}}

