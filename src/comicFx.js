import * as THREE from 'three';

/**
 * Cute 1950s retro pop-art comic VFX system unified around the scoring karateka's
 * team color (AKA Red vs AO Blue), with authentic karate point callouts:
 * - IPPON! (3 pts) — larger burst with golden trim & extra stars
 * - YUKO!  (2 pts) — medium-large vibrant team burst
 * - POW! / KIAI! (1 pt punch) — snappy cute team burst
 * - BLOCK! / SWISH! — soft cream cloud puff with defender's team halftone dots
 *
 * All canvas textures are pre-rendered once and shared across all 20+ pairs.
 */

const TEAM_PALETTES = {
  red: {
    fill: '#ff5263',
    fill2: '#dc242c',
    dotColor: 'rgba(255, 245, 235, 0.28)',
    defDotColor: 'rgba(230, 41, 41, 0.22)',
    particleTint: 0xff4757,
  },
  blue: {
    fill: '#4c94ff',
    fill2: '#1d5ee6',
    dotColor: 'rgba(240, 248, 255, 0.28)',
    defDotColor: 'rgba(31, 102, 235, 0.22)',
    particleTint: 0x3b82f6,
  },
};

const CALLOUT_DEFS = {
  IPPON: { text: 'IPPON!', scale: 1.82, points: 12, goldRim: true,  shape: 'burst'  },
  YUKO:  { text: 'YUKO!',  scale: 1.48, points: 10, goldRim: false, shape: 'burst'  },
  POW:   { text: 'POW!',   scale: 1.32, points: 9,  goldRim: false, shape: 'burst'  },
  KIAI:  { text: 'KIAI!',  scale: 1.32, points: 9,  goldRim: false, shape: 'burst'  },
  BLOCK: { text: 'BLOCK!', scale: 1.24, points: 8,  goldRim: false, shape: 'shield' },
  SWISH: { text: 'SWISH!', scale: 1.20, points: 8,  goldRim: false, shape: 'pill'   },
};

const INK = '#1e2230';

function drawCuteBurstPath(ctx, cx, cy, outerR, innerR, points) {
  ctx.beginPath();
  const step = Math.PI / points;
  for (let i = 0; i < points * 2; i++) {
    const angle = i * step - Math.PI / 2;
    const isOuter = i % 2 === 0;
    const r = isOuter ? outerR : innerR;
    const x = cx + Math.cos(angle) * r;
    const y = cy + Math.sin(angle) * r;

    if (i === 0) {
      ctx.moveTo(x, y);
    } else {
      const prevAngle = (i - 1) * step - Math.PI / 2;
      const prevR = (i - 1) % 2 === 0 ? outerR : innerR;
      const cAngle = (prevAngle + angle) * 0.5;
      const cR = (prevR + r) * 0.50;
      ctx.quadraticCurveTo(
        cx + Math.cos(cAngle) * cR,
        cy + Math.sin(cAngle) * cR,
        x,
        y,
      );
    }
  }
  ctx.closePath();
}

function drawCuteShieldPath(ctx, cx, cy, hw, hh) {
  // Cute chunky rounded chibi shield (curved top arch, soft wide cheeks, rounded bottom point)
  ctx.beginPath();
  ctx.moveTo(cx, cy - hh);
  ctx.quadraticCurveTo(cx + hw * 0.62, cy - hh * 0.98, cx + hw * 0.92, cy - hh * 0.55);
  ctx.quadraticCurveTo(cx + hw * 1.04, cy + hh * 0.25, cx + hw * 0.62, cy + hh * 0.72);
  ctx.quadraticCurveTo(cx + hw * 0.25, cy + hh * 1.02, cx, cy + hh * 1.08);
  ctx.quadraticCurveTo(cx - hw * 0.25, cy + hh * 1.02, cx - hw * 0.62, cy + hh * 0.72);
  ctx.quadraticCurveTo(cx - hw * 1.04, cy + hh * 0.25, cx - hw * 0.92, cy - hh * 0.55);
  ctx.quadraticCurveTo(cx - hw * 0.62, cy - hh * 0.98, cx, cy - hh);
  ctx.closePath();
}

function drawCutePillPath(ctx, cx, cy, hw, hh) {
  // Sleek rounded retro comic capsule pill for SWISH!
  const r = hh;
  const straight = Math.max(0, hw - r);
  ctx.beginPath();
  ctx.moveTo(cx - straight, cy - r);
  ctx.lineTo(cx + straight, cy - r);
  ctx.arc(cx + straight, cy, r, -Math.PI / 2, Math.PI / 2);
  ctx.lineTo(cx - straight, cy + r);
  ctx.arc(cx - straight, cy, r, Math.PI / 2, -Math.PI / 2);
  ctx.closePath();
}

function drawCalloutShape(ctx, cx, cy, def, inset = 0) {
  if (def.shape === 'shield') {
    drawCuteShieldPath(ctx, cx, cy, 148 - inset, 118 - inset * 0.85);
  } else if (def.shape === 'pill') {
    drawCutePillPath(ctx, cx, cy, 152 - inset, 88 - inset * 0.7);
  } else {
    drawCuteBurstPath(ctx, cx, cy, 158 - inset, 114 - inset * 0.75, def.points);
  }
}

function createCalloutTexture(def, teamKey) {
  const pal = TEAM_PALETTES[teamKey] ?? TEAM_PALETTES.red;
  const w = 512;
  const h = 320;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');

  const cx = w * 0.5;
  const cy = h * 0.52;

  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(1.36, 0.88);
  ctx.translate(-cx, -cy);

  // 1. Offset 1950s print shadow
  drawCalloutShape(ctx, cx + 6, cy + 9, def, 0);
  ctx.fillStyle = INK;
  ctx.fill();

  // 2. Main team-colored fill gradient (same cohesive red/blue palette for hits AND blocks!)
  drawCalloutShape(ctx, cx, cy, def, 0);
  const grad = ctx.createRadialGradient(cx - 24, cy - 28, 16, cx, cy, 162);
  grad.addColorStop(0, pal.fill);
  grad.addColorStop(1, pal.fill2);
  ctx.fillStyle = grad;
  ctx.fill();

  // 3. Subtle 1950s Ben-Day halftone dots clipped inside
  ctx.save();
  ctx.clip();
  ctx.fillStyle = pal.dotColor;
  const spacing = 16;
  for (let y = cy - 160; y <= cy + 160; y += spacing) {
    const rowOff = (Math.floor((y - cy) / spacing) % 2) * (spacing * 0.5);
    for (let x = cx - 170; x <= cx + 170; x += spacing) {
      ctx.beginPath();
      ctx.arc(x + rowOff, y, 3.6, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();

  // 4. Clean charcoal-ink outline + crisp inner rim (gold for IPPON!, bright white otherwise)
  drawCalloutShape(ctx, cx, cy, def, 0);
  ctx.lineWidth = 10;
  ctx.lineJoin = 'round';
  ctx.strokeStyle = INK;
  ctx.stroke();

  drawCalloutShape(ctx, cx, cy, def, 13);
  ctx.lineWidth = def.goldRim ? 7 : 4.5;
  ctx.strokeStyle = def.goldRim ? '#ffe45e' : 'rgba(255, 255, 255, 0.65)';
  ctx.stroke();
  ctx.restore();

  // 5. Little cute decorative 4-point sparkles
  const drawMiniStar = (sx, sy, sr, color) => {
    ctx.save();
    ctx.translate(sx, sy);
    ctx.beginPath();
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4;
      const r = i % 2 === 0 ? sr : sr * 0.34;
      if (i === 0) ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r);
      else ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
    ctx.lineWidth = 3.5;
    ctx.strokeStyle = INK;
    ctx.stroke();
    ctx.restore();
  };
  const starCol = def.goldRim ? '#ffe45e' : '#ffffff';
  drawMiniStar(68, 72, 18, starCol);
  drawMiniStar(w - 64, 82, 15, '#ffffff');
  drawMiniStar(w - 80, h - 66, 13, starCol);

  // 6. Bold rounded retro comic lettering
  ctx.save();
  ctx.translate(cx, cy + 2);
  ctx.rotate(-0.05);
  const fontSize = def.text.length > 5 ? 82 : 96;
  ctx.font = `900 ${fontSize}px "Arial Rounded MT Bold", "Nunito", "Fredoka", "Trebuchet MS", system-ui, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';

  ctx.fillStyle = INK;
  ctx.fillText(def.text, 5, 7);

  ctx.lineWidth = 18;
  ctx.strokeStyle = INK;
  ctx.strokeText(def.text, 0, 0);

  ctx.fillStyle = def.goldRim ? '#fff28a' : '#ffffff';
  ctx.fillText(def.text, 0, 0);
  ctx.restore();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createStarParticleTexture() {
  const s = 128;
  const c = document.createElement('canvas');
  c.width = s;
  c.height = s;
  const ctx = c.getContext('2d');
  const cx = s * 0.5;
  const cy = s * 0.5;

  ctx.beginPath();
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4;
    const r = i % 2 === 0 ? 48 : 18;
    if (i === 0) ctx.moveTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r);
    else ctx.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r);
  }
  ctx.closePath();
  ctx.fillStyle = '#ffffff';
  ctx.fill();
  ctx.lineWidth = 8;
  ctx.lineJoin = 'round';
  ctx.strokeStyle = INK;
  ctx.stroke();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createPuffParticleTexture() {
  const s = 128;
  const c = document.createElement('canvas');
  c.width = s;
  c.height = s;
  const ctx = c.getContext('2d');

  const blobs = [
    [64, 66, 30],
    [42, 68, 22],
    [86, 68, 22],
    [52, 48, 22],
    [76, 48, 22],
  ];

  ctx.fillStyle = INK;
  for (const [x, y, r] of blobs) {
    ctx.beginPath();
    ctx.arc(x, y, r + 6, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = '#fffdf7';
  for (const [x, y, r] of blobs) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createDotParticleTexture() {
  const s = 64;
  const c = document.createElement('canvas');
  c.width = s;
  c.height = s;
  const ctx = c.getContext('2d');
  ctx.beginPath();
  ctx.arc(32, 32, 20, 0, Math.PI * 2);
  ctx.fillStyle = '#ffffff';
  ctx.fill();
  ctx.lineWidth = 6;
  ctx.strokeStyle = INK;
  ctx.stroke();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class ComicFxSystem {
  constructor(scene) {
    this.scene = scene;
    this.active = [];

    // Pre-generate team-colored callout textures for both 'red' and 'blue'
    this.calloutCache = new Map();
    for (const team of ['red', 'blue']) {
      for (const [key, def] of Object.entries(CALLOUT_DEFS)) {
        this.calloutCache.set(`${team}:${key}`, {
          def,
          texture: createCalloutTexture(def, team),
        });
      }
    }

    this.starTex = createStarParticleTexture();
    this.puffTex = createPuffParticleTexture();
    this.dotTex = createDotParticleTexture();
  }

  _spawnSprite(tex, pos, {
    baseScaleX,
    baseScaleY,
    vel,
    gravity = 0,
    drag = 3.5,
    duration = 0.72,
    tint = 0xffffff,
    spin = 0,
    initialRot = 0,
    renderOrder = 20,
  }) {
    const mat = new THREE.SpriteMaterial({
      map: tex,
      color: tint,
      transparent: true,
      depthTest: true,
      depthWrite: false,
    });
    mat.rotation = initialRot;

    const sprite = new THREE.Sprite(mat);
    sprite.position.copy(pos);
    sprite.scale.set(0.01, 0.01, 1);
    sprite.renderOrder = renderOrder;
    this.scene.add(sprite);

    this.active.push({
      sprite,
      mat,
      age: 0,
      duration,
      baseScaleX,
      baseScaleY,
      vel: vel.clone(),
      gravity,
      drag,
      spin,
    });
  }

  /**
   * Spawns a team-colored retro comic burst for a scored hit:
   * - points === 3 -> IPPON!
   * - points === 2 -> YUKO!
   * - points === 1 -> POW! or KIAI!
   */
  spawnScoreImpact(worldPos, { team = 'red', points = 1, isMatchWin = false } = {}) {
    const teamKey = team === 'blue' ? 'blue' : 'red';
    const pal = TEAM_PALETTES[teamKey];

    let key = 'POW';
    if (points >= 3) key = 'IPPON';
    else if (points === 2) key = 'YUKO';
    else key = Math.random() < 0.55 ? 'POW' : 'KIAI';

    const entry = this.calloutCache.get(`${teamKey}:${key}`);
    const s = entry.def.scale * (isMatchWin ? 1.15 : 1.0);

    const burstPos = worldPos.clone().add(new THREE.Vector3(
      (Math.random() - 0.5) * 0.2,
      (points >= 3 || isMatchWin) ? 1.55 : 1.38,
      0.18,
    ));
    this._spawnSprite(entry.texture, burstPos, {
      baseScaleX: s * 1.48,
      baseScaleY: s * 0.92,
      vel: new THREE.Vector3(0, (points >= 3 || isMatchWin) ? 1.1 : 0.85, 0),
      drag: 2.8,
      duration: (points >= 3 || isMatchWin) ? 1.12 : 0.78,
      initialRot: (Math.random() - 0.5) * 0.22,
      renderOrder: (points >= 3 || isMatchWin) ? 30 : 25,
    });

    // Cohesive cartoon particles in the scorer's team color + white + warm gold
    const count = isMatchWin ? 11 : (points >= 3 ? 9 : 6);
    const tints = [pal.particleTint, 0xffffff, 0xffe45e];

    for (let i = 0; i < count; i++) {
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.4;
      const speed = (points >= 3 || isMatchWin ? 2.3 : 1.7) + Math.random() * 1.0;
      const up = 1.2 + Math.random() * 1.3;
      const kind = i % 3;
      const tex = kind === 0 ? this.starTex : (kind === 1 ? this.puffTex : this.dotTex);
      const pSize = kind === 0 ? 0.35 : (kind === 1 ? 0.40 : 0.22);
      const tint = kind === 1 ? 0xffffff : tints[i % tints.length];

      this._spawnSprite(tex, worldPos.clone().add(new THREE.Vector3(0, 0.92, 0.12)), {
        baseScaleX: pSize * (points >= 3 ? 1.2 : 1.0),
        baseScaleY: pSize * (points >= 3 ? 1.2 : 1.0),
        vel: new THREE.Vector3(Math.cos(angle) * speed, up, Math.sin(angle) * speed * 0.7),
        gravity: 3.4,
        drag: 2.2,
        duration: (isMatchWin ? 0.78 : 0.55) + Math.random() * 0.18,
        tint,
        spin: (Math.random() - 0.5) * 6.0,
        initialRot: Math.random() * Math.PI * 2,
        renderOrder: 18,
      });
    }
  }

  spawnDefense(worldPos, { team = 'red', type = 'block' } = {}) {
    const teamKey = team === 'blue' ? 'blue' : 'red';
    const key = type === 'dodge' ? 'SWISH' : 'BLOCK';
    const entry = this.calloutCache.get(`${teamKey}:${key}`);
    const s = entry.def.scale;

    const burstPos = worldPos.clone().add(new THREE.Vector3(
      (Math.random() - 0.5) * 0.2,
      1.32,
      0.16,
    ));
    this._spawnSprite(entry.texture, burstPos, {
      baseScaleX: s * 1.40,
      baseScaleY: s * 0.86,
      vel: new THREE.Vector3(0, 0.7, 0),
      drag: 3.0,
      duration: 0.65,
      initialRot: (Math.random() - 0.5) * 0.18,
      renderOrder: 22,
    });

    for (let i = 0; i < 4; i++) {
      const angle = (Math.PI * 2 * i) / 4 + Math.random() * 0.6;
      const speed = 1.2 + Math.random() * 0.6;
      this._spawnSprite(this.puffTex, worldPos.clone().add(new THREE.Vector3(0, 0.85, 0.1)), {
        baseScaleX: 0.32,
        baseScaleY: 0.32,
        vel: new THREE.Vector3(Math.cos(angle) * speed, 0.8 + Math.random() * 0.5, Math.sin(angle) * speed * 0.6),
        gravity: 1.6,
        drag: 3.2,
        duration: 0.46 + Math.random() * 0.12,
        spin: (Math.random() - 0.5) * 3.0,
        renderOrder: 16,
      });
    }
  }

  update(dt) {
    for (let i = this.active.length - 1; i >= 0; i--) {
      const fx = this.active[i];
      fx.age += dt;
      const t = fx.age / fx.duration;

      if (t >= 1.0) {
        this.scene.remove(fx.sprite);
        fx.mat.dispose();
        this.active.splice(i, 1);
        continue;
      }

      fx.vel.y -= fx.gravity * dt;
      const damp = Math.exp(-fx.drag * dt);
      fx.vel.multiplyScalar(damp);
      fx.sprite.position.addScaledVector(fx.vel, dt);
      fx.mat.rotation += fx.spin * dt;

      let scaleMul = 1.0;
      let opacity = 1.0;
      if (t < 0.18) {
        const u = t / 0.18;
        scaleMul = Math.sin(u * Math.PI * 0.5) * 1.24;
      } else if (t < 0.30) {
        const u = (t - 0.18) / 0.12;
        scaleMul = 1.24 - 0.24 * u;
      } else if (t > 0.72) {
        const u = (t - 0.72) / 0.28;
        opacity = 1.0 - u * u;
        scaleMul = 1.0 + u * 0.12;
      }

      fx.sprite.scale.set(fx.baseScaleX * scaleMul, fx.baseScaleY * scaleMul, 1);
      fx.mat.opacity = opacity;
    }
  }
}
