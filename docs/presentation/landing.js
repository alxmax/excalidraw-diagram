(() => {
  const $ = sel => document.querySelector(sel);
  const all = sel => Array.from(document.querySelectorAll(sel));
  const icons = {
    terminal:'<path d="M4 5l7 7-7 7m9-1h7"/>',
    claude:Array.from({length:14},(_,i)=>`<path d="M12 12L${i%2?12:11} ${i%3?2:3}" transform="rotate(${i*360/14} 12 12)" stroke-width="2.4"/>`).join(''),
    mouse:'<rect x="5" y="1" width="14" height="22" rx="7"/><path d="M12 6v4"/>',
    play:'<path d="M6 4Q6 2 8 3L21 11Q22 12 21 13L8 21Q6 22 6 20Z" fill="currentColor" stroke="none"/>',
    pause:'<path d="M8 5v14m8-14v14" stroke-width="3"/>',
    reset:'<path d="M4 11a8 8 0 1 1 2 7M4 5v6h6"/>',
    github:'<path stroke="none" fill="currentColor" d="M12 .7A11.5 11.5 0 0 0 8.36 23.1c.57.11.78-.25.78-.55v-2.14c-3.2.69-3.87-1.36-3.87-1.36-.52-1.33-1.28-1.69-1.28-1.69-1.04-.71.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.76 2.7 1.25 3.35.95.1-.74.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.18-3.09-.12-.29-.51-1.46.12-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.76 0c2.2-1.49 3.16-1.18 3.16-1.18.63 1.59.24 2.76.12 3.05a4.45 4.45 0 0 1 1.19 3.09c0 4.42-2.69 5.38-5.26 5.67.42.36.78 1.06.78 2.14v3.16c0 .3.2.66.79.55A11.5 11.5 0 0 0 12 .7Z"/>',
    gallery:'<rect x="5.5" y="4" width="13" height="16" rx="2"/><path d="M2 7v10M22 7v10M6 16l4-4 3 3 2-2 3 3"/><circle cx="14" cy="9" r="1"/>',
    prev:'<path d="M15 5l-7 7 7 7"/>',next:'<path d="M9 5l7 7-7 7"/>',
    copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V3H3v12h2"/>',
    close:'<path d="M5 5l14 14M5 19L19 5"/>'
  };
  function icon(el,name){
    el.innerHTML=`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]}</svg>`;
  }
  all('[data-icon]').forEach(el=>icon(el,el.dataset.icon));
  const examples=[
    ['er_diagram','A shop’s data model','Customers, addresses, orders, line items and products'],
    ['sequence_diagram','Signing in','A sign-in request and the incorrect-password branch'],
    ['ci_flow','From branch to release','Five parallel checks between a pull request and merge'],
    ['autosar_timing','AUTOSAR timing','Debouncing and ECU power states over time'],
    ['full_architecture','Plugin architecture','The plugin, its builder and the generated files'],
    ['mermaid_checkout','Checkout flow','A Mermaid checkout flow with stock and payment decisions']
  ];
  const modal=$('dialog'), zoom=$('.zoom');
  function setZoom(on){
    zoom.classList.toggle('large',on);$('#size').textContent=on?'Fit diagram':'Zoom in';
    zoom.scrollTo(0,0);
  }
  function preview([file,name,desc]){
    pauseDemo();
    $('#example-title').textContent=name;
    $('.zoom img').src=file+'.png';$('.zoom img').alt=desc;
    $('.bar a').href=file+'.png';
    setZoom(false);modal.showModal();
  }
  $('#size').onclick=zoom.onclick=()=>setZoom(!zoom.classList.contains('large'));
  $('.bar button').onclick=()=>modal.close();
  modal.onclick=e=>{if(e.target===modal)modal.close()};
  let current=0, swipe=null, dragged=false;
  const reel=$('.posters');
  const posters=[], selectors=[];
  examples.forEach(([file,name],i)=>{
    const sheet=document.createElement('button');
    sheet.innerHTML=`<img alt="" loading="lazy" draggable="false" src="${file}.png"><span>${name}</span>`;
    sheet.className='poster';
    sheet.onclick=e=>{
      if(dragged && e.detail) return;
      if(i===current) preview(examples[i]);
      else show(i);
    };
    posters.push(sheet);
    reel.append(sheet);
    const dot=document.createElement('button');
    dot.setAttribute('aria-label','Show '+name);
    dot.onclick=()=>show(i);
    selectors.push(dot);
    $('.selector').append(dot);
  });
  function show(n){
    const len=examples.length;
    current=(n+len)%len;
    $('.caption').textContent=(current+1)+' / '+len+'  ·  '+examples[current][2];
    posters.forEach((el,i)=>{
      const d=(i-current+len*1.5)%len-len/2;
      el.style.setProperty('--pos',d);
      el.style.setProperty('--distance',Math.abs(d));
      el.inert=Math.abs(d)>1;
      el.style.opacity=el.inert?0:1;
      el.tabIndex=d===0?0:-1;
      el.setAttribute('aria-label',(d===0?'Open ':'Show ')+examples[i][1]);
      selectors[i].setAttribute('aria-pressed',d===0);
    });
  }
  $('.paging [data-icon=prev]').onclick=()=>show(current-1);
  $('.paging [data-icon=next]').onclick=()=>show(current+1);
  reel.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0) return;
    swipe=e.clientX;dragged=false;
    e.target.setPointerCapture(e.pointerId);
  };
  reel.onpointerup=e=>{
    if(swipe===null||!e.isPrimary)return;
    dragged=Math.abs(e.clientX-swipe)>30;
    if(dragged)show(current+(e.clientX<swipe?1:-1));
    swipe=null;
  };
  reel.onpointercancel=()=>{swipe=null};
  document.addEventListener('keydown',e=>{
    if(modal.open||e.defaultPrevented||!['ArrowRight','ArrowLeft'].includes(e.key))return;
    const rect=reel.getBoundingClientRect();
    if(rect.top>innerHeight*.65||rect.bottom<innerHeight*.35)return;
    e.preventDefault();
    show(current+(e.key==='ArrowRight'?1:-1));
    if(reel.contains(e.target))posters[current].focus({preventScroll:true});
  });
  show(0);
  // As the gallery enters the viewport the two outer sheets fan out from the stack.
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  function reveal(){
    const offset=reel.getBoundingClientRect().top/innerHeight;
    const t=reduced.matches||!scene.playing?1:Math.max(0,Math.min(1,(1.08-offset)/.58));
    reel.style.setProperty('--spread',1-(1-t)**3);
  }
  window.addEventListener('scroll',reveal,{passive:true});
  window.addEventListener('resize',reveal);
  reveal();
  function motion(){
    icon($('#motion'),scene.playing?'pause':'play');
    const label=scene.playing?'Pause motion':'Resume motion';
    $('#motion').title=label;$('#motion').setAttribute('aria-label',label);
  }
  motion();$('#motion').onclick=()=>{scene.toggle();motion();reveal()};$('#reset').onclick=scene.reset;
  const steps=all('.steps button'), slides=all('.slide');
  const duration=5200;
  let progress=0, start=0, frame=0, active=-1;
  const choices=all('.demo-picker button');
  const demos={
    repo:{
      prompt:$('.prompt q').textContent,
      nodes:['Claude Code','Skill','Python builder','Diagram'],
      description:$('#flow').getAttribute('aria-label'),
      result:['repo_map','Repository map','The plugin files, diagram builder and CI checks'],
      basename:'repo_map'
    },
    login:{
      prompt:'Explain how this works with an Excalidraw diagram.',
      nodes:['Browser','API gateway','Auth server','User database'],
      description:'The API gateway passes the browser request to the auth server, which checks the user database.',
      result:examples.find(([file])=>file==='sequence_diagram'),
      basename:'sign-in'
    }
  };
  let demo;
  function selectDemo(key){
    if(demo===demos[key])return;
    const wasPlaying=Boolean(frame);
    pauseDemo();
    demo=demos[key];
    choices.forEach(button=>button.setAttribute('aria-pressed',button.dataset.demo===key));
    $('.prompt q').textContent=demo.prompt;
    $('#flow').setAttribute('aria-label',demo.description);
    const [file,title]=demo.result;
    $('.result img').src=file+'.png';
    $('.result img').alt='Open '+title;
    $('.filetypes').textContent=demo.basename+'.excalidraw + '+demo.basename+'.html';
    $('#flow').innerHTML=`<path d="M205 72H350M430 109V188M350 226H207" stroke="currentColor" stroke-width="3" fill="none" stroke-dasharray="7 6"/>
      <path d="M338 64l12 8-12 8M422 176l8 12 8-12M219 218l-12 8 12 8" stroke="currentColor" stroke-width="3" fill="none"/>`+
      demo.nodes.map((name,i)=>
        `<g transform="translate(${i===1||i===2?430:127} ${i>1?226:72})"><rect x="-78" y="-35" width="156" height="70" rx="12" fill="${['#e3e7ed','#badfff','#badfff','#aff0cc'][i]}" stroke="#1b2138" stroke-width="2.5"/><text y="7" font-size="18" text-anchor="middle" fill="#1b2138">${name}</text></g>`).join('');
    progress=0;
    render();
    if(wasPlaying)playDemo(true);
  }
  choices.forEach(button=>button.onclick=()=>selectDemo(button.dataset.demo));
  function render(){
    const next=Math.min(2,Math.floor(progress/duration));
    $('progress').value=progress/(3*duration);
    if(next===active)return;
    active=next;
    steps.forEach((el,i)=>{el.setAttribute('aria-pressed',i===active);slides[i].hidden=i!==active});
    $('.transport span').textContent=(active+1)+' / 3';
    if(active===1&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
      all('#flow g').forEach((el,i)=>el.animate([{opacity:0},{opacity:1}],{duration:420,delay:i*530,fill:'backwards'}));
  }
  function pauseDemo(){
    cancelAnimationFrame(frame);frame=0;
    icon($('#toggle'),'play');$('#toggle').setAttribute('aria-label','Play walkthrough');
    $('#flow').getAnimations({subtree:true}).forEach(a=>a.pause());
  }
  function playDemo(fromStart){
    if(fromStart||progress>=duration*3)progress=0;
    cancelAnimationFrame(frame);start=performance.now()-progress;
    $('#flow').getAnimations({subtree:true}).forEach(a=>a.play());
    icon($('#toggle'),'pause');$('#toggle').setAttribute('aria-label','Pause walkthrough');
    function tick(now){
      progress=Math.min(duration*3,Math.max(0,now-start));render();
      if(progress>=duration*3)pauseDemo();else frame=requestAnimationFrame(tick);
    }
    frame=requestAnimationFrame(tick);
  }
  steps.forEach((el,i)=>el.onclick=()=>{pauseDemo();progress=i*duration;render();$('#flow').getAnimations({subtree:true}).forEach(a=>a.finish())});
  $('#toggle').onclick=()=>frame?pauseDemo():playDemo(false);
  $('#play').onclick=$('#replay').onclick=()=>playDemo(true);
  $('.result').onclick=()=>preview(demo.result);
  selectDemo('repo');
  const copy=$('#copy'), original=copy.innerHTML;
  let timer;
  copy.onclick=async()=>{
    try{await navigator.clipboard.writeText($('code').textContent);copy.textContent='Copied!'}
    catch{
      const range=document.createRange();range.selectNodeContents($('code'));
      getSelection().removeAllRanges();getSelection().addRange(range);copy.textContent='Select Copy to finish';
    }
    clearTimeout(timer);timer=setTimeout(()=>copy.innerHTML=original,2500);
  };
})();
