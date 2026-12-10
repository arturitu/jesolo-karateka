import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { KaratekaTemplate, TEAM_COLORS } from './karateka.js';
import { ComicFxSystem } from './comicFx.js';
import './style.css';

const canvas = document.getElementById('scene-canvas');

// Scene & Renderer (Bright Daytime Sky + Clean Concrete Floor)
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xcce6ff);
scene.fog = new THREE.Fog(0xdceeff, 42, 110);

// Fixed far-out isometric camera (rotation & zoom locked; smooth ground panning across the 20-pair crowd)
const camera = new THREE.PerspectiveCamera(30, window.innerWidth / window.innerHeight, 0.1, 200);
camera.position.set(9.5, 16.5, 22.5);

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NoToneMapping;

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.enableRotate = false;
controls.enableZoom = false; // Fixed close isometric zoom
controls.enablePan = true;
controls.screenSpacePanning = false;
controls.panSpeed = 1.1;
controls.target.set(0, 0.55, 0);
controls.mouseButtons = {
  LEFT: THREE.MOUSE.PAN,
  MIDDLE: THREE.MOUSE.PAN,
  RIGHT: THREE.MOUSE.PAN,
};
controls.touches = {
  ONE: THREE.TOUCH.PAN,
  TWO: THREE.TOUCH.PAN,
};

const MAX_PAN_RADIUS = 13.0;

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

// Bright, near-unlit daytime illumination covering the whole 20-pair crowd
const ambientLight = new THREE.AmbientLight(0xffffff, 1.55);
scene.add(ambientLight);

const hemiLight = new THREE.HemisphereLight(0xf4f9ff, 0xd8dce0, 0.95);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xfffdf8, 0.85);
sunLight.position.set(8.0, 16.0, 9.0);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(1024, 1024);
sunLight.shadow.camera.near = 1;
sunLight.shadow.camera.far = 42;
sunLight.shadow.camera.left = -16;
sunLight.shadow.camera.right = 16;
sunLight.shadow.camera.top = 16;
sunLight.shadow.camera.bottom = -16;
sunLight.shadow.bias = -0.0005;
sunLight.shadow.radius = 3;
scene.add(sunLight);

// Clean Architectural Concrete Floor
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

const comicFx = new ComicFxSystem(scene);
const fxPosTmp = new THREE.Vector3();

// ---------------------------------------------------------------------------
// 20-Pair Autonomous & Click-Interactive Combat Crowd
// ---------------------------------------------------------------------------

const PAIR_COUNT = 20;
const PAIR_HALF_DIST = 0.72; // Close punch range with zero head overlap!
const WIN_POINT_DIFF = 4;    // Match ends when one fighter leads by MORE than 4 points (diff > 4)

const ATTACK_MOVES = ['kiai_attack', 'fury_combat'];
const DEFENSE_MOVES = ['block', 'dodge', 'focus', 'taunt'];
const QUIET_MOVES = ['block', 'dodge', 'taunt', 'focus', 'proud', 'meditation', 'bow'];

function pick(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

/** Rolls authentic karate scoring points: Ippon (3), Yuko (2), or Punch (1). */
function rollAttackPoints() {
  const r = Math.random();
  if (r < 0.18) return 3; // Ippon!
  if (r < 0.50) return 2; // Yuko!
  return 1;               // Puño (POW! / KIAI!)
}

function getStanceForDeficit(deficit) {
  if (deficit >= 3) return Math.random() < 0.5 ? 'exhausted' : 'dizzy';
  return Math.random() < 0.25 ? 'focus' : 'idle';
}

class PairMatch {
  constructor(template, { x, z, pairYaw, autoPlay = true }) {
    this.group = new THREE.Group();
    this.group.position.set(x, 0, z);
    this.group.rotation.y = pairYaw;
    scene.add(this.group);

    // Slight 3/4 turn toward camera (~52° instead of 90° profile) so both faces are clearly visible!
    const faceCameraTurn = 0.28 + Math.random() * 0.06;
    const redInst = template.spawn({ team: 'red', name: 'KaratekaRed' });
    redInst.root.position.set(-PAIR_HALF_DIST, 0, 0);
    redInst.root.rotation.y = Math.PI * faceCameraTurn;
    redInst.update(Math.random() * 0.9);
    this.group.add(redInst.root);

    const blueInst = template.spawn({ team: 'blue', name: 'KaratekaBlue' });
    blueInst.root.position.set(PAIR_HALF_DIST, 0, 0);
    blueInst.root.rotation.y = -Math.PI * faceCameraTurn;
    blueInst.update(Math.random() * 0.9);
    this.group.add(blueInst.root);

    this.red = { instance: redInst, side: -1, score: 0, targetX: -PAIR_HALF_DIST, pair: this };
    this.blue = { instance: blueInst, side: 1, score: 0, targetX: PAIR_HALF_DIST, pair: this };
    this.matchOver = false;
    this.timers = [];
    this.nextAutoExchange = autoPlay ? (1.2 + Math.random() * 4.2) : Infinity;

    if (autoPlay && Math.random() < 0.45) {
      redInst.playAnimation(pick(['idle', 'focus', 'block', 'taunt', 'proud']), { fadeDuration: 0 });
      blueInst.playAnimation(pick(['idle', 'focus', 'block', 'taunt', 'meditation']), { fadeDuration: 0 });
    }
  }

  clearTimers() {
    for (const id of this.timers) clearTimeout(id);
    this.timers = [];
  }

  schedule(fn, ms) {
    const id = setTimeout(fn, ms);
    this.timers.push(id);
  }

  resetMatch() {
    this.clearTimers();
    this.matchOver = false;
    this.red.score = 0;
    this.blue.score = 0;
    this.red.targetX = -PAIR_HALF_DIST;
    this.blue.targetX = PAIR_HALF_DIST;

    this.red.instance.playAnimation('bow', { fadeDuration: 0.18 });
    this.blue.instance.playAnimation('bow', { fadeDuration: 0.18 });

    this.schedule(() => {
      this.red.instance.playAnimation('idle', { fadeDuration: 0.22 });
      this.blue.instance.playAnimation('idle', { fadeDuration: 0.22 });
    }, 1150);
  }

  resolveHit(attacker, defender, attackAnim) {
    const points = rollAttackPoints();
    attacker.score += points;
    const isMatchWin = (attacker.score - defender.score) > WIN_POINT_DIFF;

    // Subtle lunge + knockback keeping giant heads safely apart
    attacker.targetX = attacker.side * (PAIR_HALF_DIST - 0.08);
    defender.targetX = defender.side * (PAIR_HALF_DIST + (points >= 3 ? 0.18 : 0.13));

    attacker.instance.playAnimation(attackAnim, { fadeDuration: 0.12 });

    this.schedule(() => {
      const reactAnim = (isMatchWin || points >= 3)
        ? 'hit_damage'
        : (Math.random() < 0.72 ? 'hit_damage' : 'shock');
      defender.instance.playAnimation(reactAnim, { fadeDuration: 0.08 });

      // Team-colored retro comic burst: IPPON! (3), YUKO! (2), POW!/KIAI! (1)
      fxPosTmp.copy(this.group.position);
      comicFx.spawnScoreImpact(fxPosTmp, {
        team: attacker.instance.team,
        points,
        isMatchWin,
      });
    }, 200);

    if (isMatchWin) {
      this.matchOver = true;
      this.schedule(() => {
        attacker.targetX = attacker.side * PAIR_HALF_DIST;
        defender.targetX = defender.side * (PAIR_HALF_DIST + 0.10);
        attacker.instance.playAnimation('victory', { fadeDuration: 0.2 });
        defender.instance.playAnimation('defeated', { fadeDuration: 0.25 });
      }, 820);

      this.schedule(() => {
        if (this.matchOver) {
          attacker.instance.playAnimation('proud', { fadeDuration: 0.3 });
        }
      }, 2600);
      return;
    }

    this.schedule(() => {
      attacker.targetX = attacker.side * PAIR_HALF_DIST;
      defender.targetX = defender.side * PAIR_HALF_DIST;
      const attDeficit = defender.score - attacker.score;
      const defDeficit = attacker.score - defender.score;
      attacker.instance.playAnimation(getStanceForDeficit(attDeficit), { fadeDuration: 0.24 });
      defender.instance.playAnimation(getStanceForDeficit(defDeficit), { fadeDuration: 0.24 });
    }, 1050);
  }

  triggerExchange(initiator) {
    if (this.matchOver) {
      this.resetMatch();
      return;
    }

    this.clearTimers();
    const opponent = initiator === this.red ? this.blue : this.red;
    const initIsAttack = Math.random() < 0.62;
    const oppIsAttack = Math.random() < 0.52;

    if (initIsAttack && oppIsAttack) {
      if (Math.random() < 0.55) {
        this.resolveHit(initiator, opponent, pick(ATTACK_MOVES));
      } else {
        this.resolveHit(opponent, initiator, pick(ATTACK_MOVES));
      }
      return;
    }

    if (initIsAttack && !oppIsAttack) {
      const defMove = pick(DEFENSE_MOVES);
      const hitConnects = defMove === 'taunt' || defMove === 'focus'
        ? Math.random() < 0.75
        : Math.random() < 0.32;

      if (hitConnects) {
        this.resolveHit(initiator, opponent, pick(ATTACK_MOVES));
      } else {
        initiator.targetX = initiator.side * (PAIR_HALF_DIST - 0.06);
        opponent.targetX = opponent.side * (PAIR_HALF_DIST + (defMove === 'dodge' ? 0.12 : 0.04));
        initiator.instance.playAnimation(pick(ATTACK_MOVES), { fadeDuration: 0.12 });
        opponent.instance.playAnimation(defMove, { fadeDuration: 0.10 });

        if (defMove === 'block' || defMove === 'dodge') {
          this.schedule(() => {
            fxPosTmp.copy(this.group.position);
            comicFx.spawnDefense(fxPosTmp, { team: opponent.instance.team, type: defMove });
          }, 190);
        }

        this.schedule(() => {
          initiator.targetX = initiator.side * PAIR_HALF_DIST;
          opponent.targetX = opponent.side * PAIR_HALF_DIST;
          initiator.instance.playAnimation(getStanceForDeficit(opponent.score - initiator.score), { fadeDuration: 0.22 });
          opponent.instance.playAnimation(
            defMove === 'dodge' ? 'proud' : getStanceForDeficit(initiator.score - opponent.score),
            { fadeDuration: 0.22 },
          );
        }, 950);
      }
      return;
    }

    if (!initIsAttack && oppIsAttack) {
      const defMove = pick(DEFENSE_MOVES);
      const hitConnects = defMove === 'taunt' || defMove === 'focus'
        ? Math.random() < 0.72
        : Math.random() < 0.35;

      if (hitConnects) {
        this.resolveHit(opponent, initiator, pick(ATTACK_MOVES));
      } else {
        opponent.targetX = opponent.side * (PAIR_HALF_DIST - 0.06);
        initiator.targetX = initiator.side * (PAIR_HALF_DIST + (defMove === 'dodge' ? 0.12 : 0.04));
        opponent.instance.playAnimation(pick(ATTACK_MOVES), { fadeDuration: 0.12 });
        initiator.instance.playAnimation(defMove, { fadeDuration: 0.10 });

        if (defMove === 'block' || defMove === 'dodge') {
          this.schedule(() => {
            fxPosTmp.copy(this.group.position);
            comicFx.spawnDefense(fxPosTmp, { team: initiator.instance.team, type: defMove });
          }, 190);
        }

        this.schedule(() => {
          initiator.targetX = initiator.side * PAIR_HALF_DIST;
          opponent.targetX = opponent.side * PAIR_HALF_DIST;
          opponent.instance.playAnimation(getStanceForDeficit(initiator.score - opponent.score), { fadeDuration: 0.22 });
          initiator.instance.playAnimation(
            defMove === 'dodge' ? 'proud' : getStanceForDeficit(opponent.score - initiator.score),
            { fadeDuration: 0.22 },
          );
        }, 950);
      }
      return;
    }

    const m1 = pick(QUIET_MOVES);
    const m2 = pick(QUIET_MOVES);
    initiator.targetX = initiator.side * PAIR_HALF_DIST;
    opponent.targetX = opponent.side * PAIR_HALF_DIST;
    initiator.instance.playAnimation(m1, { fadeDuration: 0.18 });
    opponent.instance.playAnimation(m2, { fadeDuration: 0.18 });

    this.schedule(() => {
      initiator.instance.playAnimation(getStanceForDeficit(opponent.score - initiator.score), { fadeDuration: 0.24 });
      opponent.instance.playAnimation(getStanceForDeficit(initiator.score - opponent.score), { fadeDuration: 0.24 });
    }, 1150);
  }

  update(dt) {
    for (const f of [this.red, this.blue]) {
      f.instance.update(dt);
      f.instance.root.position.x = THREE.MathUtils.lerp(
        f.instance.root.position.x,
        f.targetX,
        Math.min(1, dt * 10),
      );
    }

    if (Number.isFinite(this.nextAutoExchange)) {
      this.nextAutoExchange -= dt;
      if (this.nextAutoExchange <= 0) {
        this.triggerExchange(Math.random() < 0.5 ? this.red : this.blue);
        this.nextAutoExchange = this.matchOver
          ? (3.6 + Math.random() * 2.0)
          : (2.2 + Math.random() * 3.8);
      }
    }
  }
}

const pairs = [];
const fighterByInstance = new Map();
const clickableRoots = [];

// Generate 20 clean non-overlapping pair positions across the concrete courtyard
function generatePairPositions(count) {
  const spots = [{ x: 0, z: 0, pairYaw: 0.14 }]; // Featured center pair facing camera
  const minDist = 2.65;
  let attempts = 0;

  while (spots.length < count && attempts < 2000) {
    attempts++;
    const x = (Math.random() * 2 - 1) * 11.5;
    const z = (Math.random() * 2 - 1) * 9.5;
    if (Math.hypot(x, z) > 12.2) continue;

    let ok = true;
    for (const s of spots) {
      if (Math.hypot(x - s.x, z - s.z) < minDist) {
        ok = false;
        break;
      }
    }
    if (ok) {
      // Random pair rotation biased so both faces stay readable from the isometric camera
      const pairYaw = (Math.random() * 2 - 1) * 0.62;
      spots.push({ x, z, pairYaw });
    }
  }
  return spots;
}

// ---------------------------------------------------------------------------
// Pointer Raycasting (Click Any Fighter in Any Pair, Drag to Pan)
// ---------------------------------------------------------------------------

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
const hitSphere = new THREE.Sphere(new THREE.Vector3(), 0.62);
const hitWorldPos = new THREE.Vector3();
const hitPoint = new THREE.Vector3();
let pointerDownPos = { x: 0, y: 0 };

function getHitFighterState(clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);

  let closest = null;
  let closestDistSq = Infinity;

  for (const pair of pairs) {
    for (const fighter of [pair.red, pair.blue]) {
      fighter.instance.root.getWorldPosition(hitWorldPos);
      hitSphere.center.set(hitWorldPos.x, hitWorldPos.y + 0.72, hitWorldPos.z);
      if (raycaster.ray.intersectSphere(hitSphere, hitPoint)) {
        const dSq = camera.position.distanceToSquared(hitPoint);
        if (dSq < closestDistSq) {
          closestDistSq = dSq;
          closest = fighter;
        }
      }
    }
  }
  return closest;
}

canvas.addEventListener('pointerdown', (e) => {
  pointerDownPos = { x: e.clientX, y: e.clientY };
});

canvas.addEventListener('pointermove', (e) => {
  const hit = getHitFighterState(e.clientX, e.clientY);
  canvas.classList.toggle('hovering-fighter', Boolean(hit));
});

canvas.addEventListener('pointerup', (e) => {
  const dx = e.clientX - pointerDownPos.x;
  const dy = e.clientY - pointerDownPos.y;
  if (Math.hypot(dx, dy) > 6) return;

  const hit = getHitFighterState(e.clientX, e.clientY);
  if (hit) {
    hit.pair.triggerExchange(hit);
    // Pause auto-play briefly on the pair you just clicked so you stay in control
    if (Number.isFinite(hit.pair.nextAutoExchange)) {
      hit.pair.nextAutoExchange = 4.5;
    }
  }
});

window.addEventListener('keydown', (e) => {
  if (e.code === 'Space' && pairs.length > 0) {
    e.preventDefault();
    const p = pairs[0];
    p.triggerExchange(Math.random() < 0.5 ? p.red : p.blue);
  }
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ---------------------------------------------------------------------------
// Bootstrap: Load Shared GLB Template Once & Spawn 20 Pairs (40 Karatekas!)
// ---------------------------------------------------------------------------

async function init() {
  const template = await KaratekaTemplate.load('./');
  const spots = generatePairPositions(PAIR_COUNT);

  spots.forEach((spot, idx) => {
    // Center pair waits for your clicks (no surprise auto-play); the other 19 pairs spar organically!
    const pair = new PairMatch(template, {
      x: spot.x,
      z: spot.z,
      pairYaw: spot.pairYaw,
      autoPlay: idx > 0,
    });
    pairs.push(pair);
    fighterByInstance.set(pair.red.instance, pair.red);
    fighterByInstance.set(pair.blue.instance, pair.blue);
    clickableRoots.push(pair.red.instance.root, pair.blue.instance.root);
  });
}

init().catch((err) => {
  console.error('Failed to initialize Jesolo Karateka:', err);
});

// Render loop
const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  for (const p of pairs) {
    p.update(dt);
  }
  comicFx.update(dt);

  controls.update();

  // Gently clamp panning radius across the 20-pair courtyard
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
