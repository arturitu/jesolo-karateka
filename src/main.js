import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { KaratekaTemplate } from './karateka.js';
import './style.css';

const canvas = document.getElementById('scene-canvas');

// Scene & Renderer (Bright Daytime Sky + Clean Concrete Floor)
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xcce6ff);
scene.fog = new THREE.Fog(0xdceeff, 36, 95);

// Fixed Isometric Camera (narrow FOV for crisp isometric feel, zoomable & lightly pannable)
const camera = new THREE.PerspectiveCamera(28, window.innerWidth / window.innerHeight, 0.1, 200);
camera.position.set(2.2, 3.9, 5.8);

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NoToneMapping;

// Fixed isometric angle: rotation disabled, smooth constrained pan + zoom enabled
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.enableRotate = false;
controls.enablePan = true;
controls.screenSpacePanning = false; // Pan parallel to the concrete ground
controls.panSpeed = 0.85;
controls.target.set(0, 0.55, 0);
controls.minDistance = 2.6;
controls.maxDistance = 42.0;
controls.mouseButtons = {
  LEFT: THREE.MOUSE.PAN,
  MIDDLE: THREE.MOUSE.DOLLY,
  RIGHT: THREE.MOUSE.PAN,
};
controls.touches = {
  ONE: THREE.TOUCH.PAN,
  TWO: THREE.TOUCH.DOLLY_PAN,
};

const MAX_PAN_RADIUS = 3.2;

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

// Bright, near-unlit daytime illumination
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

// Clean Architectural Concrete Floor (no rings or UI markers)
function createConcreteTexture() {
  const size = 512;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const ctx = c.getContext('2d');

  ctx.fillStyle = '#c8cdd3';
  ctx.fillRect(0, 0, size, size);

  for (let i = 0; i < 6000; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const r = Math.random() * 2.2 + 0.4;
    const v = 184 + Math.floor(Math.random() * 34);
    ctx.fillStyle = `rgba(${v},${v + 2},${v + 5},0.22)`;
    ctx.fillRect(x, y, r, r);
  }

  ctx.strokeStyle = 'rgba(130, 138, 148, 0.16)';
  ctx.lineWidth = 2;
  ctx.strokeRect(1, 1, size - 2, size - 2);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(42, 42);
  return tex;
}

const floor = new THREE.Mesh(
  new THREE.CircleGeometry(95, 64),
  new THREE.MeshStandardMaterial({
    map: createConcreteTexture(),
    color: 0xd6dbe0,
    roughness: 0.96,
    metalness: 0.0,
  }),
);
floor.rotation.x = -Math.PI / 2;
floor.position.y = 0;
floor.receiveShadow = true;
scene.add(floor);

// ---------------------------------------------------------------------------
// Organic Close-Quarters Combat Simulation (Zero UI — Pure Visual Storytelling)
// ---------------------------------------------------------------------------

const BASE_X = 0.62; // Close punch range without giant chibi heads clipping
const MAX_HP = 3;

const ATTACK_MOVES = ['kiai_attack', 'fury_combat'];
const DEFENSE_MOVES = ['block', 'dodge', 'focus', 'taunt'];

function pick(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

const fighters = [];
let redState = null;
let blueState = null;
let matchOver = false;
let exchangeTimers = [];

function clearTimers() {
  for (const id of exchangeTimers) clearTimeout(id);
  exchangeTimers = [];
}

function schedule(fn, ms) {
  const id = setTimeout(fn, ms);
  exchangeTimers.push(id);
}

function getStanceForHp(hp) {
  if (hp <= 1) return Math.random() < 0.5 ? 'exhausted' : 'dizzy';
  return Math.random() < 0.25 ? 'focus' : 'idle';
}

function resetMatch() {
  clearTimers();
  matchOver = false;
  redState.hp = MAX_HP;
  blueState.hp = MAX_HP;
  redState.targetX = -BASE_X;
  blueState.targetX = BASE_X;

  // Respectful bow to open the new round, then settle into fighting stance
  redState.instance.playAnimation('bow', { fadeDuration: 0.18 });
  blueState.instance.playAnimation('bow', { fadeDuration: 0.18 });

  schedule(() => {
    redState.instance.playAnimation('idle', { fadeDuration: 0.22 });
    blueState.instance.playAnimation('idle', { fadeDuration: 0.22 });
  }, 1150);
}

function resolveHit(attacker, defender, attackAnim) {
  defender.hp = Math.max(0, defender.hp - 1);

  // Subtle physical lunge + knockback
  attacker.targetX = attacker.side * (BASE_X - 0.14);
  defender.targetX = defender.side * (BASE_X + 0.16);

  attacker.instance.playAnimation(attackAnim, { fadeDuration: 0.12 });

  // Impact reaction timed to the punch landing
  schedule(() => {
    const reactAnim = defender.hp === 0
      ? 'hit_damage'
      : (Math.random() < 0.72 ? 'hit_damage' : 'shock');
    defender.instance.playAnimation(reactAnim, { fadeDuration: 0.08 });
  }, 200);

  if (defender.hp === 0) {
    // KO! Natural transition to Victory vs Defeated
    matchOver = true;
    schedule(() => {
      attacker.targetX = attacker.side * BASE_X;
      defender.targetX = defender.side * (BASE_X + 0.12);
      attacker.instance.playAnimation('victory', { fadeDuration: 0.2 });
      defender.instance.playAnimation('defeated', { fadeDuration: 0.25 });
    }, 820);

    // Winner occasionally strikes a proud pose after celebrating
    schedule(() => {
      if (matchOver) {
        attacker.instance.playAnimation('proud', { fadeDuration: 0.3 });
      }
    }, 2600);
    return;
  }

  // Recover back to fighting stance (or dizzy/exhausted if down to 1 HP!)
  schedule(() => {
    attacker.targetX = attacker.side * BASE_X;
    defender.targetX = defender.side * BASE_X;
    attacker.instance.playAnimation(getStanceForHp(attacker.hp), { fadeDuration: 0.24 });
    defender.instance.playAnimation(getStanceForHp(defender.hp), { fadeDuration: 0.24 });
  }, 1050);
}

function triggerExchange(clickedFighterState) {
  if (!redState || !blueState) return;

  if (matchOver) {
    resetMatch();
    return;
  }

  clearTimers();
  const initiator = clickedFighterState;
  const opponent = initiator === redState ? blueState : redState;

  // Each fighter randomly rolls an attack or defense/mindgame action
  const initIsAttack = Math.random() < 0.62;
  const oppIsAttack = Math.random() < 0.52;

  if (initIsAttack && oppIsAttack) {
    // Both attack -> clash! Either initiator wins the exchange or opponent counters
    const initWins = Math.random() < 0.55;
    if (initWins) {
      resolveHit(initiator, opponent, pick(ATTACK_MOVES));
    } else {
      resolveHit(opponent, initiator, pick(ATTACK_MOVES));
    }
    return;
  }

  if (initIsAttack && !oppIsAttack) {
    // Initiator attacks, opponent attempts defense — either cleanly blocked/dodged OR guard broken!
    const defMove = pick(DEFENSE_MOVES);
    const hitConnects = defMove === 'taunt' || defMove === 'focus'
      ? Math.random() < 0.75
      : Math.random() < 0.32;

    if (hitConnects) {
      resolveHit(initiator, opponent, pick(ATTACK_MOVES));
    } else {
      // Clean block or dodge!
      initiator.targetX = initiator.side * (BASE_X - 0.12);
      opponent.targetX = opponent.side * (BASE_X + (defMove === 'dodge' ? 0.14 : 0.04));
      initiator.instance.playAnimation(pick(ATTACK_MOVES), { fadeDuration: 0.12 });
      opponent.instance.playAnimation(defMove, { fadeDuration: 0.10 });

      schedule(() => {
        initiator.targetX = initiator.side * BASE_X;
        opponent.targetX = opponent.side * BASE_X;
        initiator.instance.playAnimation(getStanceForHp(initiator.hp), { fadeDuration: 0.22 });
        opponent.instance.playAnimation(
          defMove === 'dodge' ? 'proud' : getStanceForHp(opponent.hp),
          { fadeDuration: 0.22 },
        );
      }, 950);
    }
    return;
  }

  if (!initIsAttack && oppIsAttack) {
    // Initiator defends while opponent attacks — opponent can land a hit or get blocked/dodged!
    const defMove = pick(DEFENSE_MOVES);
    const hitConnects = defMove === 'taunt' || defMove === 'focus'
      ? Math.random() < 0.72
      : Math.random() < 0.35;

    if (hitConnects) {
      resolveHit(opponent, initiator, pick(ATTACK_MOVES));
    } else {
      opponent.targetX = opponent.side * (BASE_X - 0.12);
      initiator.targetX = initiator.side * (BASE_X + (defMove === 'dodge' ? 0.14 : 0.04));
      opponent.instance.playAnimation(pick(ATTACK_MOVES), { fadeDuration: 0.12 });
      initiator.instance.playAnimation(defMove, { fadeDuration: 0.10 });

      schedule(() => {
        initiator.targetX = initiator.side * BASE_X;
        opponent.targetX = opponent.side * BASE_X;
        opponent.instance.playAnimation(getStanceForHp(opponent.hp), { fadeDuration: 0.22 });
        initiator.instance.playAnimation(
          defMove === 'dodge' ? 'proud' : getStanceForHp(initiator.hp),
          { fadeDuration: 0.22 },
        );
      }, 950);
    }
    return;
  }

  // Both pick defense / mindgame (block, dodge, taunt, focus, meditation, bow, proud)
  const quietMoves = ['block', 'dodge', 'taunt', 'focus', 'proud', 'meditation', 'bow'];
  const m1 = pick(quietMoves);
  const m2 = pick(quietMoves);
  initiator.targetX = initiator.side * BASE_X;
  opponent.targetX = opponent.side * BASE_X;
  initiator.instance.playAnimation(m1, { fadeDuration: 0.18 });
  opponent.instance.playAnimation(m2, { fadeDuration: 0.18 });

  schedule(() => {
    initiator.instance.playAnimation(getStanceForHp(initiator.hp), { fadeDuration: 0.24 });
    opponent.instance.playAnimation(getStanceForHp(opponent.hp), { fadeDuration: 0.24 });
  }, 1150);
}

// ---------------------------------------------------------------------------
// Pointer Raycasting (Click Fighter to Trigger Exchange, Drag to Pan)
// ---------------------------------------------------------------------------

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let pointerDownPos = { x: 0, y: 0 };

function getHitFighterState(clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);

  const roots = fighters.map((f) => f.instance.root);
  const hits = raycaster.intersectObjects(roots, true);
  for (const hit of hits) {
    const inst = hit.object.userData?.karateka;
    if (inst) {
      return fighters.find((f) => f.instance === inst) ?? null;
    }
  }
  return null;
}

canvas.addEventListener('pointerdown', (e) => {
  pointerDownPos = { x: e.clientX, y: e.clientY };
});

canvas.addEventListener('pointermove', (e) => {
  const hit = getHitFighterState(e.clientX, e.clientY);
  canvas.classList.toggle('hovering-fighter', Boolean(hit));
});

canvas.addEventListener('pointerup', (e) => {
  // Ignore pan drags
  const dx = e.clientX - pointerDownPos.x;
  const dy = e.clientY - pointerDownPos.y;
  if (Math.hypot(dx, dy) > 6) return;

  const hit = getHitFighterState(e.clientX, e.clientY);
  if (hit) {
    triggerExchange(hit);
  }
});

window.addEventListener('keydown', (e) => {
  if (e.code === 'Space') {
    e.preventDefault();
    triggerExchange(Math.random() < 0.5 ? redState : blueState);
  }
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ---------------------------------------------------------------------------
// Bootstrap
// ---------------------------------------------------------------------------

async function init() {
  const template = await KaratekaTemplate.load('./');

  const redInst = template.spawn({ team: 'red', name: 'KaratekaRed' });
  redInst.root.position.set(-BASE_X, 0, 0);
  redInst.root.rotation.y = Math.PI * 0.44; // Facing Blue closely
  scene.add(redInst.root);

  const blueInst = template.spawn({ team: 'blue', name: 'KaratekaBlue' });
  blueInst.root.position.set(BASE_X, 0, 0);
  blueInst.root.rotation.y = -Math.PI * 0.44; // Facing Red closely
  blueInst.update(0.38);
  scene.add(blueInst.root);

  redState = { instance: redInst, side: -1, hp: MAX_HP, targetX: -BASE_X };
  blueState = { instance: blueInst, side: 1, hp: MAX_HP, targetX: BASE_X };
  fighters.push(redState, blueState);
}

init().catch((err) => {
  console.error('Failed to initialize Jesolo Karateka:', err);
});

// Render loop
const clock = new THREE.Clock();
const prevTarget = new THREE.Vector3();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  for (const f of fighters) {
    f.instance.update(dt);
    // Smooth physical lunge / knockback interpolation along X
    f.instance.root.position.x = THREE.MathUtils.lerp(
      f.instance.root.position.x,
      f.targetX,
      Math.min(1, dt * 10),
    );
  }

  prevTarget.copy(controls.target);
  controls.update();

  // Gently clamp panning radius so the fighters never get lost off-screen
  const panLen = Math.hypot(controls.target.x, controls.target.z);
  if (panLen > MAX_PAN_RADIUS) {
    const scale = MAX_PAN_RADIUS / panLen;
    const clampedX = controls.target.x * scale;
    const clampedZ = controls.target.z * scale;
    camera.position.x += clampedX - controls.target.x;
    camera.position.z += clampedZ - controls.target.z;
    controls.target.x = clampedX;
    controls.target.z = clampedZ;
  }
  controls.target.y = 0.55;

  renderer.render(scene, camera);
}
animate();
