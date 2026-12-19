// Orthographic projection. Each drawing uses its own local XY coordinates.
const scene = (() => {
  const stage = document.querySelector('#stage');
  const area = stage.parentElement;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const ink = '#221f30';
  const line = (d, color = ink, width = 3, rest = '') =>
    `<path d="${d}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" ${rest}/>`;
  const shape = (d, fill, stroke = ink, w = 3) =>
    `<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${w}" stroke-linejoin="round"/>`;
  const text = (x,y,s,size=27,c=ink) =>
    `<text x="${x}" y="${y}" font-family="system-ui,sans-serif" font-weight="700" font-size="${size}" fill="${c}" text-anchor="middle">${s}</text>`;
  const group = (id, inside) => `<g id="${id}">${inside}</g>`;
  const at = (x,y,inside) => `<g transform="translate(${x} ${y})">${inside}</g>`;
  const star = (x,y,s,c) => `<g transform="translate(${x} ${y}) scale(${s})">${shape('M0 -23 Q2 -2 17 0 Q1 2 0 23 Q-1 3 -17 0 Q-2 -2 0 -23Z',c,ink,2.4)}</g>`;
  const defs = `<defs>
    <pattern id="dots" width="21" height="21" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="#c6bfd3"/></pattern>
    <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(32)"><path d="M1 0V6" stroke="#36256e" stroke-width="1.8" opacity=".48"/></pattern>
    <linearGradient id="lilac" x2="1" y2="1"><stop stop-color="#ebe4ff"/><stop offset="1" stop-color="#c1a8ff"/></linearGradient>
    <linearGradient id="purple" x2="1" y2="1"><stop stop-color="#b39bff"/><stop offset="1" stop-color="#9172fb"/></linearGradient>
    <linearGradient id="paper" x2=".6" y2="1"><stop stop-color="white"/><stop offset="1" stop-color="#fdfcff"/></linearGradient>
    <linearGradient id="silver"><stop stop-color="#a9a4b9"/><stop offset=".25" stop-color="white"/><stop offset=".65" stop-color="#d8d6e0"/><stop offset="1" stop-color="#858399"/></linearGradient>
    <filter id="soft" x="-60%" y="-70%" width="220%" height="250%"><feGaussianBlur stdDeviation="17"/></filter>
    <marker id="arrow" orient="auto" markerWidth="12" markerHeight="11" refX="8" refY="5"><path d="M1 2L8 5L1 8" stroke="${ink}" stroke-width="1" stroke-linejoin="round" fill="none"/></marker>
  </defs>`;
  const board = 'M-234 -199 Q-21 -202 235 -198 Q257 -197 256 -175 L257 174 Q258 198 235 198 Q20 201 -234 199 Q-258 200 -257 175 L-256 -174 Q-256 -200 -234 -199Z';
  function card(x,y,w,h,fill,label,icon){
    const d = `M14 1 Q${w/2} -1 ${w-14} 1 Q${w} 0 ${w} 14 L${w-1} ${h-13} Q${w} ${h+1} ${w-15} ${h} L14 ${h+1} Q-1 ${h} 0 ${h-14} L1 13 Q0 0 14 1Z`;
    return at(x,y,at(2,5,shape(d,'#d7cfe9',ink,2))+shape(d,fill)+
      line(`M3 16 Q1 -2 16 3 L${w-15} -1 M${w+1} 20 L${w-3} ${h-4} M9 ${h+3} L${w-28} ${h-1}`,ink,1.3)+
      at(31,h/2,icon)+text(w/2+21,h/2+9,label));
  }
  const user = '<circle cy="-9" r="9" fill="#fff" stroke="#221f30" stroke-width="3"/>'+shape('M-16 15 Q-16 0 0 2 Q17 1 16 15Z','#fff');
  const server = shape('M-17 -17H17V-3H-17Z M-17 2H17V16H-17Z','#fff')+line('M-10 -10h2M-10 9h2 M1 -10h9M1 9h9',ink,2.4);
  const db = shape('M-15 -12V13C-15 22 15 22 15 13V-12Z','#fff')+line('M-15 0 C-15 10 15 10 15 0')+'<ellipse cy="-12" rx="15" ry="6" fill="white" stroke="#221f30" stroke-width="3"/>';
  const bolt = shape('M3 -20L-14 3L-2 2L-4 19L14 -5L2 -4Z','#fff');
  const connect = d=>line(d,ink,3.8,'marker-end="url(#arrow)"');
  const drawing =
    connect('M0 -93 Q-2 -73 0 -52')+
    connect('M-27 37 L-27 56 Q-27 67 -42 67 L-122 66 Q-137 65 -137 80 L-137 98')+
    connect('M25 37 L25 56 Q26 67 43 67 L124 66 Q138 66 137 81 L137 98')+
    card(-86,-172,172,67,'#ffdf89','Client',user)+card(-81,-44,162,69,'#bba3ff','API',server)+
    card(-219,106,166,66,'#93e7cb','Data',db)+card(51,106,174,66,'#ffaeb7','Cache',bolt)+
    line('M-111 -49l-17 -9M-102 -60l-9 -19 M-116 -33l-20 1 M100 -23l18 -9M97 -37l6 -13',ink,3.2)+
    line('M-190 51Q-177 6 -191 -39T-200 -119Q-185 -150 -107 -142',ink,2.4,'stroke-dasharray="9 10" marker-end="url(#arrow)"')+
    shape('M163 -121C141 -147 113 -116 129 -96C142 -79 185 -94 163 -121Z','#fff1ab')+
    line('M139 -106l7 6 13 -15',ink,3.4);
  function layer(i,face,rim,art){
    return group('shadow'+i,shape(board,'#38227c','none'))+
      group('rim'+i,shape(board,rim)+shape(board,'url(#hatch)',ink,3.2))+
      group('face'+i,shape(board,face)+shape(board,'url(#dots)','none')+
      line('M-249 162L-251 -175Q-252 -196 -228 -195L185 -201 M-239 195 Q-40 201 212 194 M253 171L258 -146',ink,1.5)+art);
  }
  const pencil =
    shape('M-27 -310L-27 -82 L-2 -4 Q0 1 3 -4 L27 -82L27 -310 Q27 -325 0 -325Q-27 -325 -27 -310','#ffce97',ink,3.8)+
    shape('M10 -94L27 -85 L2 -6Z','#d59261','none')+
    shape('M-27 -309 Q-27 -326 0 -326Q27 -326 27 -309L27 -272H-27Z','#ff99ae')+
    line('M-19 -300L-19 -310Q-18 -317 -7 -317','#ffe3e8',5)+
    shape('M-27 -246L-27 -82 Q-18 -93 -9 -82Q0 -94 9 -82Q18 -93 27 -82V-246Z','#a887ff')+
    shape('M-27 -246V-82Q-18 -94 -9 -82V-246Z','#dcd0ff',ink,2.1)+
    shape('M9 -246V-82Q18 -94 27 -82V-246Z','#6940cf',ink,2.1)+
    line('M-19 -227L-19 -108 M-5 -230L-6 -196','#fff',2.4)+
    line('M18 -196L18 -120 M13 -192L13 -133','#422c9c',1.8)+
    shape('M-28 -284Q0 -279 28 -284V-247Q2 -242 -28 -247Z','url(#silver)')+
    line('M-27 -276Q0 -272 27 -276 M-27 -254Q1 -250 27 -254 M-27 -260Q0 -256 27 -260',ink,1.8)+
    shape('M-9 -26Q-1 -33 9 -26L2 -3Q0 3 -2 -3Z',ink);
  function sketch(){
    return defs+layer(0,'url(#lilac)','#9780e7',line('M-226 158H-104 M-226 142H-159 M-226 126H-190','#7963bc',3))+
      layer(1,'url(#purple)','#6445bc',line('M-222 159H222V-157H-222Z','#e7dfff',3,'stroke-dasharray="12 10"'))+
      layer(2,'url(#paper)','#e7e2f0',drawing)+
      group('penShadow','<g opacity=".18" filter="url(#soft)">'+shape('M-16 0L-26 -305H25L15 0Z','#352269','none')+'</g>')+
      group('pen',pencil)+
      star(102,110,1.18,'#ffda68')+star(144,75,.62,'#fff')+star(672,478,1.1,'#a385ff')+
      line('M36 347 Q-6 362 14 390 Q37 410 45 390 C57 363 -8 405 44 456 Q66 474 85 461',ink,2.6)+
      line('M624 122l-9 -26 M641 116l5 -22 M608 135l-17 -11',ink,3.4)+
      '<g transform="translate(642 639) rotate(-8)">'+text(0,0,'drag to rotate',21)+
      line('M-99 -16Q-105 -40 -62 -75 M-83 -73L-62 -75L-62 -56',ink,2.5)+'</g>';
  }
  let playing=!reduced.matches, yaw=0, tilt=0, aim=0, pitch=0, clock=0, last=0, frame=0, drag, scroll=0;
  let ids={};
  const move=(id,t)=>ids[id].setAttribute('transform',t);
  const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
  function paint(){
    const a=.47+yaw+.035*Math.sin(clock*.7)-scroll*.45;
    const b=.815+tilt+.026*Math.cos(clock*.8)-scroll*.13;
    const c=Math.cos(a),s=Math.sin(a),d=Math.cos(b),v=Math.sin(b);
    const x=366, y=347+Math.sin(clock*1.35)*6;
    const matrix=(px,py)=>`matrix(${c} ${s*d} ${-s} ${c*d} ${px} ${py})`;
    for(let i=0;i<3;i++){
      const z=(i-1)*(114+scroll*92+6*Math.sin(clock*1.45))+15;
      const px=x, py=y-z*v;
      move('face'+i,matrix(px,py));move('rim'+i,matrix(px,py+v*16));
      move('shadow'+i,matrix(px-4,py+(i?56:33)));
    }
    const pen=`rotate(${37+Math.sin(clock)*2+8*Math.sin(yaw)})`;
    const lift=8*Math.sin(clock*1.7)-scroll*132;
    move('pen',`translate(${523+20*Math.sin(yaw)} ${361+lift}) ${pen}`);
    move('penShadow',`translate(${526+20*Math.sin(yaw)} ${409+lift}) ${pen}`);
  }
  function update(now){
    frame=0;
    if(document.hidden||area.getBoundingClientRect().bottom<0) return;
    if(playing) clock+=Math.min(.045,(now-last)/1000);
    last=now;
    const easing=reduced.matches?1:.18;
    yaw+=(aim-yaw)*easing;tilt+=(pitch-tilt)*easing;
    paint();
    if(playing||Math.abs(aim-yaw)+Math.abs(pitch-tilt)>.0005) request();
  }
  function request(){if(!frame) frame=requestAnimationFrame(update)}
  function reset(){aim=pitch=0;request()}
  function init(){
    stage.innerHTML=sketch();
    ids=Object.fromEntries([...stage.querySelectorAll('[id]')].map(el=>[el.id,el]));
    for(let i=0;i<3;i++){
      ids['shadow'+i].setAttribute('opacity',i?'.19':'.32');
      ids['shadow'+i].setAttribute('filter','url(#soft)');
    }
    reset();paint();
  }
  area.addEventListener('pointerdown',e=>{
    if (!e.isPrimary || e.button !== 0) return;
    drag=[e.clientX,e.clientY,aim,pitch,e.pointerId];
    area.setPointerCapture(e.pointerId);
  });
  area.addEventListener('pointermove',e=>{
    if(!drag || drag[4]!==e.pointerId)return;
    aim=drag[2]-(e.clientX-drag[0])*.009;
    pitch=clamp(drag[3]-(e.clientY-drag[1])*.004,-.36,.32);request();
  });
  area.addEventListener('lostpointercapture',e=>{
    if(drag && drag[4]===e.pointerId)drag=null;
  });
  area.addEventListener('dblclick',reset);
  area.addEventListener('keydown',e=>{
    if(e.key==='Home') reset();
    else if(e.key==='ArrowLeft'||e.key==='ArrowRight') aim += e.key === 'ArrowLeft' ? .2 : -.2;
    else if(e.key==='ArrowUp'||e.key==='ArrowDown') pitch = clamp(pitch + (e.key === 'ArrowUp' ? .1 : -.1), -.36, .32);
    else return;
    e.preventDefault();request();
  });
  window.addEventListener('scroll',()=>{scroll=reduced.matches?0:clamp(scrollY/innerHeight,0,1);request()},{passive:true});
  document.addEventListener('visibilitychange',request);
  window.addEventListener('resize',request);
  init();
  return {reset,get playing(){return playing},toggle(){playing=!playing;request()}};
})();
