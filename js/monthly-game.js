// Render each ingredient once. Compositing the layers keeps the game and story export
// usable on low-power devices without an active WebGL context during play.
const el = id => document.getElementById(id);
const screen = el('burger');
const ctx = screen.getContext('2d');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const tr = (key, n) => window.BABDODUK_STR[document.documentElement.lang === 'en' ? 'en' : 'ko']['monthly.' + key].replace('{n}', n);
const colors = ['#ed8c28', '#703120', '#ffbd14', '#e94223', '#6bbb33', '#ee8620'];
const heights = [70, 55, 26, 45, 38, 114];
const recipe = [1, 2, 3, 4];
const art = [];
const bestKey = 'babdoduk-burger-best';
let best = 0;
try { best = Number(localStorage.getItem(bestKey)) || 0; } catch { /* session only */ }
const target = Number(location.hash.match(/^#challenge=(\d{1,3})$/)?.[1] ?? -1);
let state = 'ready', score = 0, offset = 0, start = 0, frame;
let stack = [0, 1, 2, 1, 3, 4, 5];

async function sculpt() {
  const T = await import('./vendor/three-0.186.1/three.module.js');
  const renderer = new T.WebGLRenderer({ alpha: true, antialias: true });
  renderer.setSize(640, 400);
  const scene = new T.Scene();
  const camera = new T.OrthographicCamera(-1.6, 1.6, 1, -1, .01, 30);
  camera.position.set(0, 2.7, 9);
  camera.lookAt(0, 0, 0);
  scene.add(new T.HemisphereLight(0xfffaff, 0xffbb99, 1.65));
  for (const [x,y,z,p] of [[-4,6,4,2.5],[3,2,-3,3]]) {
    const light = new T.DirectionalLight(0xfff7ed, p);
    light.position.set(x,y,z);
    scene.add(light);
  }
  for (let i = 0; i < colors.length; i++) {
    const group = new T.Group();
    scene.add(group);
    function mesh(geometry, color, gloss = 20) {
      const item = new T.Mesh(geometry, new T.MeshPhongMaterial({ color, shininess: gloss, specular: 0x39322a, side: T.DoubleSide }));
      group.add(item);
      return item;
    }
    if (i === 2) {
      const geo = new T.BoxGeometry(1.99,.095,1.99,32,1,32);
      const pos = geo.attributes.position;
      for (let j=0; j<pos.count; j++) {
        const r = Math.hypot(pos.getX(j),pos.getZ(j));
        pos.setY(j,pos.getY(j)-2.7*Math.max(0,r-1.02)**2+.09);
      }
      geo.computeVertexNormals();
      mesh(geo, colors[i]).rotation.y = .47;
    } else {
      const geo = new T.SphereGeometry(1, 100, 48);
      const pos = geo.attributes.position;
      for (let j=0; j<pos.count; j++) {
        const x=pos.getX(j), z=pos.getZ(j), y=pos.getY(j);
        const a=Math.atan2(z,x), r=Math.hypot(x,z);
        const wave=Math.sin(11*a)+.45*Math.cos(17*a);
        const noise=Math.sin(37*x+4*y)*Math.sin(27*z+6*y);
        const radius=[1.1,1.14,0,1.09,1.22,1.12][i];
        const scale=radius*(1+(i===4?.063*wave:i===1?.024*noise:0));
        const h=i===5 ? (y>0 ? .64*y-.23 : -.23+.085*y) :
          Math.sign(y)*Math.pow(Math.abs(y),.34)*heights[i]/360;
        pos.setXYZ(j,x*scale,h+(i===4?.09*r*wave:i===1?.018*noise:0),z*scale);
      }
      geo.computeVertexNormals();
      mesh(geo,colors[i]);
      if (i===5) {
        for (let j=0; j<45; j++) {
          const r=.97*Math.sqrt((j+.5)/45), a=j*2.4;
          const seed=mesh(new T.SphereGeometry(1,10,8),0xffebbd);
          seed.scale.set(.027,.022,.068);
          seed.position.set(r*Math.cos(a),.64*Math.sqrt(1-(r/1.12)**2)-.22,r*Math.sin(a));
          seed.rotation.y=a*3;
        }
      }
    }
    renderer.render(scene,camera);
    const layer=document.createElement('canvas');
    layer.width=640;
    layer.height=400;
    layer.getContext('2d').drawImage(renderer.domElement,0,0);
    art.push(layer);
    scene.remove(group);
    group.children.forEach(item => { item.geometry.dispose(); item.material.dispose(); });
  }
  renderer.dispose();
  renderer.forceContextLoss();
  draw();
}

function layer(type,x,y) {
  if (art[type]) return ctx.drawImage(art[type],x-256,y-160,512,320);
  const radius = type===4 ? 194 : 180;
  const h = heights[type];
  for (const top of [false,true]) {
    ctx.fillStyle = colors[type];
    ctx.beginPath();
    ctx.ellipse(x,y+(top?-1:1)*h*.25,radius,50+h*.32,0,0,Math.PI*2);
    ctx.fill();
    if (!top) { ctx.fillStyle='#36130055'; ctx.fill(); }
  }
  if (type===5) {
    ctx.fillStyle='#fff1bf';
    for(let j=0;j<34;j++) {
      const r=Math.sqrt(j/34);
      ctx.beginPath();
      ctx.ellipse(x+150*r*Math.cos(j*2.4),y-32+64*r*Math.sin(j*2.4),8,3,j,0,Math.PI*2);
      ctx.fill();
    }
  }
}

function tolerance() {
  return Math.max(40,95-score*5);
}

function draw(layers=stack) {
  ctx.clearRect(0,0,800,520);
  ctx.save();
  const visible=layers.slice(-7);
  const playing=state==='playing' && layers===stack;
  const height=visible.reduce((h,i)=>h+heights[i],0);
  const scale=Math.min(1,(playing?238:350)/height);
  ctx.translate(400,410);
  ctx.scale(scale,scale);
  if (layers.length<=7) {
    ctx.fillStyle='#14206a66';
    ctx.beginPath();
    ctx.ellipse(0,30,210,58,0,0,2*Math.PI);
    ctx.fill();
  }
  let y=0;
  for (const type of visible) {
    layer(type,0,y-heights[type]/2);
    y-=heights[type];
  }
  ctx.restore();
  if (playing) {
    ctx.fillStyle='#ffffff55';
    ctx.fillRect(195,485,410,8);
    ctx.fillStyle='#e4ff73';
    ctx.fillRect(400-tolerance(),481,2*tolerance(),16);
    ctx.fillStyle='#fff';
    ctx.fillRect(394+offset,470,12,38);
    ctx.save();
    ctx.translate(400+offset,92);
    ctx.scale(scale,scale);
    layer(recipe[score%4],0,0);
    ctx.restore();
  }
}

function labels() {
  el('game-best').textContent=tr('best',best);
  el('game-button').textContent=tr(state==='ready'?'play':state==='playing'?'drop':'again',score);
  const challenge=target>=0 ? tr(score>target?'win':'target',target) : '';
  el('game-hint').textContent=state==='playing'?tr('aim'):
    state==='ready'?challenge||tr('hint'):tr('end',score)+' '+challenge;
  el('game-actions').hidden=state!=='done';
}

function tick(time) {
  const elapsed=Math.max(0,time-start);
  const phase=(reduced.matches ? Math.floor(elapsed/350)*Math.PI/4 : elapsed*Math.min(.006,.002+score*.00022));
  offset=195*Math.cos(phase)*(score%2?1:-1);
  draw();
  frame=requestAnimationFrame(tick);
}

el('game-play').addEventListener('click',()=>{
  cancelAnimationFrame(frame);
  if (state!=='playing') {
    state='playing';
    stack=[0];
    score=0;
  } else {
    const hit=Math.abs(offset)<=tolerance();
    if (hit) {
      stack.push(recipe[score%4]);
      score++;
    }
    if (!hit || score===999) {
      stack.push(5);
      state='done';
      best=Math.max(score,best);
      try { localStorage.setItem(bestKey,String(best)); } catch { /* session only */ }
      draw();
    }
  }
  if (state==='playing') {
    start=performance.now();
    tick(start);
  }
  labels();
});

el('game-send').addEventListener('click',async()=>{
  const url=location.origin+location.pathname+'#challenge='+score;
  try {
    if (navigator.share) return await navigator.share({text:tr('end',score)+' '+tr('poster'),url});
    await navigator.clipboard.writeText(url);
    el('game-hint').textContent=tr('sent');
  } catch (error) {
    if (error.name!=='AbortError') window.prompt(tr('manual'),url);
  }
});

function saveStory(room) {
  const { rank, meals } = el('monthly-result').dataset;
  const month = el('monthly-month').selectedOptions[0]?.text;
  if (room) draw([0,1,2,1,3,4,5]);
  const card=document.createElement('canvas');
  card.width=1080;
  card.height=1920;
  const c=card.getContext('2d');
  c.fillStyle='#244cd9';
  c.fillRect(0,0,1080,1920);
  c.drawImage(screen,-60,590,1200,780);
  if (room) draw();
  c.textAlign='center';
  function line(text,y,size,color='#fff') {
    c.fillStyle=color;
    c.font='900 '+size+'px "Noto Sans KR", sans-serif';
    c.fillText(text,540,y,970);
  }
  line(room ? month+'   /   '+tr('title') : 'BABDODUK   /   BURGER STACK',290,44);
  line(room ? tr('rank',rank) : tr('end',score),530,144,'#e4ff73');
  line(room ? tr('count',meals) : tr('poster'),1440,86);
  line(location.host+location.pathname,1570,40);
  const link=document.createElement('a');
  link.href=card.toDataURL();
  link.download='babdoduk-'+(room?'monthly':score)+'.png';
  link.click();
}

el('game-card').addEventListener('click',()=>saveStory(false));
el('monthly-result').addEventListener('click',()=>saveStory(true));
if (target>=0) el('monthly-game').scrollIntoView({block:'center'});

document.addEventListener('babdoduk-lang',labels);
labels();
draw();
if (document.createElement('canvas').getContext('webgl2')) sculpt().catch(()=>draw());
