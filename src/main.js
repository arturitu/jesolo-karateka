import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { KaratekaTemplate } from './karateka.js';
import './style.css';

// Paired combat scenarios for the "Duelo Random" button
const DUEL_PAIRS = [
  ['kiai_attack', 'hit_damage'],
  ['hit_damage', 'kiai_attack'],
  ['kiai_attack', 'block'],
  ['block', 'fury_combat'],
  ['fury_combat', 'dodge'],
  ['dodge', 'kiai_attack'],
  ['taunt', 'fury_combat'],
  ['fury_combat', 'shock'],
  ['victory', 'defeated'],
  ['defeated', 'victory'],
  ['bow', 'bow'],
  ['meditation', 'meditation'],
  ['proud', 'exhausted'],
  ['kiai_attack', 'dizzy'],
  ['focus', 'focus'],
];

const canvas = document.getElementById('scene-canvas');
const labelRed = document.getElementById('label-red');
const labelBlue = document.getElementById('label-blue');
const badgeRed = document.getElementById('badge-red');
const badgeBlue = document.getElementById('badge-blue');
const btnRandom = document.getElementById('btn-random');
const btnDuel = document.getElementById('btn-duel');
const btnSwap = document.getElementById('btn-swap');
const btnBones = document.getElementById('btn-bones');
const btnDrawer = document.getElementById('btn-drawer');
const animDrawer = document.getElementById('anim-drawer');
const animGrid = document.getElementById('anim-grid');
const targetToggle = document.getElementById('target-toggle');

// Scene & Renderer (Bright Daytime Sky + Concrete Floor)
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xcce6ff);
scene.fog = new THREE.Fog(0xdceeff, 36, 95);

const camera = new THREE.PerspectiveCamera(40, window.innerWidth / window.innerHeight, 0.1, 180);
camera.position.set(0, 1.85, 4.55);

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NoToneMapping;

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.target.set(0, 0.78, 0);
controls.minDistance = 1.6;
controls.maxDistance = 42.0;
controls.maxPolarAngle = Math.PI * 0.49;

// Daytime Sky Gradient Dome
function buildDaySkyDome() {
  const skyGeo = new THREE.SphereGeometry(120, 32, 20);
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uTopColor: { value: new THREE.Color(0x5ca9f5) },
      uMidColor: { value: new THREE.Color(0xb7defc) },
      uHorizonColor: { value: new THREE.Color(0xeef6ff) },
    },
    vertexShader: `
      varying vec3 vWorldPos;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform vec3 uTopColor;
      uniform vec3 uMidColor;
      uniform vec3 uHorizonColor;
      varying vec3 vWorldPos;
      void main() {
        float h = clamp(normalize(vWorldPos).y, 0.0, 1.0);
        vec3 col = mix(uHorizonColor, uMidColor, smoothstep(0.0, 0.28, h));
        col = mix(col, uTopColor, smoothstep(0.22, 0.85, h));
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  scene.add(new THREE.Mesh(skyGeo, skyMat));
}
buildDaySkyDome();

// Bright, near-unlit daytime illumination (soft ambient fill + gentle overhead shadow)
const ambientLight = new THREE.AmbientLight(0xffffff, 1.55);
scene.add(ambientLight);

const hemiLight = new THREE.HemisphereLight(0xf4f9ff, 0xd8dce0, 0.95);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xfffdf8, 0.85);
sunLight.position.set(3.2, 7.0, 3.8);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 1;
sunLight.shadow.camera.far = 18;
sunLight.shadow.camera.left = -4.0;
sunLight.shadow.camera.right = 4.0;
sunLight.shadow.camera.top = 4.0;
sunLight.shadow.camera.bottom = -4.0;
sunLight.shadow.bias = -0.0005;
sunLight.shadow.radius = 4;
scene.add(sunLight);

// Procedural architectural concrete texture
function createConcreteTexture() {
  const size = 512;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const ctx = c.getContext('2d');

  ctx.fillStyle = '#c8cdd3';
  ctx.fillRect(0, 0, size, size);

  // Subtle cement speckle & aggregate grain
  for (let i = 0; i < 6000; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const r = Math.random() * 2.2 + 0.4;
    const v = 184 + Math.floor(Math.random() * 34);
    ctx.fillStyle = `rgba(${v},${v + 2},${v + 5},0.22)`;
    ctx.fillRect(x, y, r, r);
  }

  // Subtle concrete slab seam lines
  ctx.strokeStyle = 'rgba(130, 138, 148, 0.18)';
  ctx.lineWidth = 2;
  ctx.strokeRect(1, 1, size - 2, size - 2);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(42, 42);
  return tex;
}

// Concrete Ground + Subtle Painted Red/Blue Court Rings
function buildConcreteArena() {
  const group = new THREE.Group();

  const concreteMat = new THREE.MeshStandardMaterial({
    map: createConcreteTexture(),
    color: 0xd6dbe0,
    roughness: 0.96,
    metalness: 0.0,
  });
  const floor = new THREE.Mesh(new THREE.CircleGeometry(95, 64), concreteMat);
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = 0;
  floor.receiveShadow = true;
  group.add(floor);

  // Subtle painted Red & Blue corner rings on the cement floor
  const redRing = new THREE.Mesh(
    new THREE.RingGeometry(0.42, 0.49, 40),
    new THREE.MeshBasicMaterial({ color: 0xef3333, transparent: true, opacity: 0.55 }),
  );
  redRing.rotation.x = -Math.PI / 2;
  redRing.position.set(-0.92, 0.003, 0);
  group.add(redRing);

  const blueRing = new THREE.Mesh(
    new THREE.RingGeometry(0.42, 0.49, 40),
    new THREE.MeshBasicMaterial({ color: 0x2974ff, transparent: true, opacity: 0.55 }),
  );
  blueRing.rotation.x = -Math.PI / 2;
  blueRing.position.set(0.92, 0.003, 0);
  group.add(blueRing);

  // Subtle painted center court line
  const centerLine = new THREE.Mesh(
    new THREE.PlaneGeometry(0.03, 2.8),
    new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.45 }),
  );
  centerLine.rotation.x = -Math.PI / 2;
  centerLine.position.y = 0.002;
  group.add(centerLine);

  scene.add(group);
  return { redRing, blueRing };
}

const arena = buildConcreteArena();

// App state
let redFighter = null;
let blueFighter = null;
let showBones = false;
let drawerTarget = 'both';
let swapped = false;
const fighters = [];

function updateLabels() {
  if (redFighter) {
    const m = redFighter.template.metaById.get(redFighter.currentAnimId);
    labelRed.textContent = m ? m.label : redFighter.currentAnimId;
  }
  if (blueFighter) {
    const m = blueFighter.template.metaById.get(blueFighter.currentAnimId);
    labelBlue.textContent = m ? m.label : blueFighter.currentAnimId;
  }
}

function triggerRandomBoth() {
  if (!redFighter || !blueFighter) return;
  redFighter.playRandomAnimation(true);
  blueFighter.playRandomAnimation(true);
  updateLabels();
}

function triggerRandomDuel() {
  if (!redFighter || !blueFighter) return;
  const [a, b] = DUEL_PAIRS[Math.floor(Math.random() * DUEL_PAIRS.length)];
  redFighter.playAnimation(a);
  blueFighter.playAnimation(b);
  updateLabels();
}

function populateAnimationDrawer(animations) {
  animGrid.innerHTML = '';
  for (const item of animations) {
    const btn = document.createElement('button');
    btn.className = 'anim-pill';
    btn.textContent = item.label;
    btn.title = item.label;
    btn.addEventListener('click', () => {
      if (drawerTarget === 'both' || drawerTarget === 'red') {
        redFighter?.playAnimation(item.id);
      }
      if (drawerTarget === 'both' || drawerTarget === 'blue') {
        blueFighter?.playAnimation(item.id);
      }
      updateLabels();
    });
    animGrid.appendChild(btn);
  }
}

// Raycasting for direct click/tap on Red or Blue karateka
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let pointerDownPos = { x: 0, y: 0 };

function getHitFighter(clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);

  const roots = fighters.map((f) => f.root);
  const hits = raycaster.intersectObjects(roots, true);
  for (const hit of hits) {
    if (hit.object.userData?.karateka) {
      return hit.object.userData.karateka;
    }
  }
  return null;
}

canvas.addEventListener('pointerdown', (e) => {
  pointerDownPos = { x: e.clientX, y: e.clientY };
});

canvas.addEventListener('pointermove', (e) => {
  const hit = getHitFighter(e.clientX, e.clientY);
  canvas.classList.toggle('hovering-fighter', Boolean(hit));
});

canvas.addEventListener('pointerup', (e) => {
  // Ignore orbit drags
  const dx = e.clientX - pointerDownPos.x;
  const dy = e.clientY - pointerDownPos.y;
  if (Math.hypot(dx, dy) > 6) return;

  const hit = getHitFighter(e.clientX, e.clientY);
  if (hit) {
    hit.playRandomAnimation(true);
    updateLabels();
  } else {
    triggerRandomBoth();
  }
});

// UI Button handlers
btnRandom.addEventListener('click', triggerRandomBoth);
btnDuel.addEventListener('click', triggerRandomDuel);

badgeRed.addEventListener('click', () => {
  redFighter?.playRandomAnimation(true);
  updateLabels();
});

badgeBlue.addEventListener('click', () => {
  blueFighter?.playRandomAnimation(true);
  updateLabels();
});

btnSwap.addEventListener('click', () => {
  swapped = !swapped;
  redFighter?.setTeamColor(swapped ? 'blue' : 'red');
  blueFighter?.setTeamColor(swapped ? 'red' : 'blue');
  arena.redRing.material.color.setHex(swapped ? 0x2974ff : 0xef3333);
  arena.blueRing.material.color.setHex(swapped ? 0xef3333 : 0x2974ff);
});

btnBones.addEventListener('click', () => {
  showBones = !showBones;
  btnBones.classList.toggle('active', showBones);
  for (const f of fighters) {
    f.setShowBones(showBones, scene);
  }
});

btnDrawer.addEventListener('click', () => {
  const isHidden = animDrawer.hasAttribute('hidden');
  if (isHidden) {
    animDrawer.removeAttribute('hidden');
  } else {
    animDrawer.setAttribute('hidden', '');
  }
  btnDrawer.classList.toggle('active', isHidden);
});

targetToggle.addEventListener('click', (e) => {
  const btn = e.target.closest('.target-btn');
  if (!btn) return;
  drawerTarget = btn.dataset.target;
  for (const b of targetToggle.querySelectorAll('.target-btn')) {
    b.classList.toggle('active', b === btn);
  }
});

window.addEventListener('keydown', (e) => {
  if (e.code === 'Space') {
    e.preventDefault();
    triggerRandomBoth();
  } else if (e.key.toLowerCase() === 'd') {
    triggerRandomDuel();
  }
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// Bootstrap: Load shared GLB template once & spawn Red vs Blue
async function init() {
  const template = await KaratekaTemplate.load('./');

  redFighter = template.spawn({ team: 'red', name: 'KaratekaRed' });
  redFighter.root.position.set(-0.92, 0, 0);
  redFighter.root.rotation.y = Math.PI * 0.24; // Facing toward Blue & camera
  scene.add(redFighter.root);
  fighters.push(redFighter);

  blueFighter = template.spawn({ team: 'blue', name: 'KaratekaBlue' });
  blueFighter.root.position.set(0.92, 0, 0);
  blueFighter.root.rotation.y = -Math.PI * 0.24; // Facing toward Red & camera
  // Slightly offset idle phase so both fighters breathe organically
  blueFighter.update(0.38);
  scene.add(blueFighter.root);
  fighters.push(blueFighter);

  populateAnimationDrawer(template.manifest.animations);
  updateLabels();
}

init().catch((err) => {
  console.error('Failed to initialize Jesolo Karateka:', err);
});

// Render loop
const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  for (const f of fighters) {
    f.update(dt);
  }
  controls.update();
  renderer.render(scene, camera);
}
animate();
