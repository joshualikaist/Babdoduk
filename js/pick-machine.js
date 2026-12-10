const machine = document.getElementById('pickMachine');
const stage = document.getElementById('pickStage');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const forcedColors = matchMedia('(forced-colors: active)');

if (machine && stage && !reducedMotion.matches && !forcedColors.matches) {
  mountMachine(machine, stage).catch(() => {
    // The inline poster and the capsule draw work independently of the 3D layer.
  });
}

async function mountMachine(machine, stage) {
  const canvas = machine.querySelector('canvas');
  const poster = machine.querySelector('img');
  const context = canvas.getContext('webgl2', { alpha: true, antialias: true, powerPreference: 'low-power' });
  if (!context) return;

  const [THREE, { GLTFLoader }] = await Promise.all([
    import('./vendor/three-0.186.1/three.module.js'),
    import('./vendor/three-0.186.1/addons/loaders/GLTFLoader.js'),
  ]);
  const model = await new GLTFLoader().loadAsync(new URL('../images/pick/machine.glb', import.meta.url).href);
  if (!model.animations.length || reducedMotion.matches || forcedColors.matches || context.isContextLost()) return;

  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'low-power' });
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.7));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  scene.add(model.scene, new THREE.HemisphereLight(0xfff8f0, 0xcfc2df, 1.7));
  addLight(3.0, [-3, 6, 4]);
  addLight(1.3, [3, 4, -3]);
  const camera = new THREE.OrthographicCamera(-1.75, 1.75, 1.75, -1.75, .1, 50);
  camera.position.set(3.2, 4.15, 9);
  camera.lookAt(0, 1.32, .04);
  const mixer = new THREE.AnimationMixer(model.scene);
  const actions = model.animations.map(clip => {
    const action = mixer.clipAction(clip);
    action.setLoop(THREE.LoopOnce, 1);
    action.clampWhenFinished = true;
    return action;
  });
  const duration = Math.max(...model.animations.map(clip => clip.duration));
  const events = new AbortController();
  let frame = 0;
  const paint = () => renderer.render(scene, camera);

  function addLight(intensity, position) {
    const light = new THREE.DirectionalLight(0xfff5ec, intensity);
    light.position.set(...position);
    scene.add(light);
  }

  function reset() {
    cancelAnimationFrame(frame);
    frame = 0;
    actions.forEach(action => action.reset().play());
    mixer.setTime(0);
  }

  const resize = new ResizeObserver(() => {
    const size = Math.round(machine.getBoundingClientRect().width);
    if (size <= 0) return;
    renderer.setSize(size, size, false);
    paint();
  });
  resize.observe(machine);

  stage.addEventListener('pick-machine-cycle', event => {
    reset();
    const start = performance.now();
    const length = event.detail.milliseconds;
    const advance = now => {
      const progress = Math.min(1, (now - start) / length);
      mixer.setTime(progress * duration);
      paint();
      if (progress < 1) frame = requestAnimationFrame(advance);
    };
    frame = requestAnimationFrame(advance);
  }, { signal: events.signal });

  stage.addEventListener('pick-machine-rest', () => {
    reset();
    paint();
  }, { signal: events.signal });

  function showPoster() {
    cancelAnimationFrame(frame);
    resize.disconnect();
    events.abort();
    canvas.hidden = true;
    poster.hidden = false;
    renderer.dispose();
  }

  canvas.addEventListener('webglcontextlost', showPoster, { once: true, signal: events.signal });
  for (const query of [reducedMotion, forcedColors]) {
    query.addEventListener('change', event => {
      if (event.matches) showPoster();
    }, { signal: events.signal });
  }

  const size = Math.round(machine.getBoundingClientRect().width);
  renderer.setSize(size, size, false);
  reset();
  paint();
  canvas.hidden = false;
  poster.hidden = true;
}
