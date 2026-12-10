import * as THREE from 'three';

/**
 * Cute 1950s retro pop-art comic VFX system for karate impacts, blocks, dodges & IPPON KOs.
 * All textures are pre-rendered once onto offscreen canvases and shared across all pairs
 * so 20+ simultaneous duels run with zero texture allocations or GC pressure.
 */

const CALLOUT_STYLES = {
  IPPON: {
    text: 'IPPON!',
    fill: '#ffd94a',
    fill2: '#ff8a5b',
    dotColor: 'rgba(255, 72, 96, 0.24)',
    textFill: '#ff2e4c',
    outline: '#1e2230',
    scale: 1.85,
    points: 12,
  },
  WAZA_ARI: {
    text: 'WAZA-ARI!',
    fill: '#ffe678',
    fill2: '#ffb55a',
    dotColor: 'rgba(255, 110, 80, 0.20)',
    textFill: '#ff4b3e',
    outline: '#1e2230',
    scale: 1.50,
    points: 10,
  },
  YUKO: {
    text: 'YUKO!',
    fill: '#fff08a',
    fill2: '#ffd166',
    dotColor: 'rgba(255, 130, 100, 0.22)',
    textFill: '#ef3340',
    outline: '#1e2230',
    scale: 1.42,
    points: 10,
  },
  KIAI: {
    text: 'KIAI!',
    fill: '#ff9ebb',
    fill2: '#ff6b8b',
    dotColor: 'rgba(255, 255, 255, 0.28)',
    textFill: '#fffdf5',
    outline: '#1e2230',
    scale: 1.38,
    points: 10,
  },
  POW: {
    text: 'POW!',
    fill: '#ffde59',
    fill2: '#ff914d',
    dotColor: 'rgba(255, 65, 85, 0.22)',
    textFill: '#ffffff',
    outline: '#1e2230',
    scale: 1.40,
    points: 10,
  },
  BOP: {
    text: 'BOP!',
    fill: '#ffb5d8',
    fill2: '#ff85b3',
    dotColor: 'rgba(255, 255, 255, 0.28)',
    textFill: '#fff8d6',
    outline: '#1e2230',
    scale: 1.34,
    points: 9,
  },
  BLOCK: {
    text: 'BLOCK!',
    fill: '#9be7ff',
    fill2: '#6ec6ff',
    dotColor: 'rgba(255, 255, 255, 0.28)',
    textFill: '#ffffff',
    outline: '#1e2230',
    scale: 1.24,
    points: 8,
    puffy: true,
  },
  SWISH: {
    text: 'SWISH!',
    fill: '#c8f7dc',
    fill2: '#80e5b5',
    dotColor: 'rgba(255, 255, 255, 0.30)',
    textFill: '#ffffff',
    outline: '#1e2230',
    scale: 1.18,
    points: 8,
    puffy: true,
  },
};

function drawCuteBurstPath(ctx, cx, cy, outerR, innerR, points, puffy = false) {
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
    } else if (puffy) {
      // Soft scalloped 1950s cloud-puff curve
      const prevAngle = (i - 1) * step - Math.PI / 2;
      const midAngle = (prevAngle + angle) * 0.5;
      const ctrlR = isOuter ? outerR * 1.06 : innerR * 1.12;
      ctx.quadraticCurveTo(
        cx + Math.cos(midAngle) * ctrlR,
        cy + Math.sin(midAngle) * ctrlR,
        x,
        y,
      );
    } else {
      // Softly rounded retro comic starburst (cute, never razor-spiky)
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

function createCalloutTexture(spec) {
  const w = 512;
  const h = 320;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');

  const cx = w * 0.5;
  const cy = h * 0.52;

  ctx.save();
  // Stretch slightly horizontally into a cute retro comic oval starburst
  ctx.translate(cx, cy);
  ctx.scale(1.36, 0.88);
  ctx.translate(-cx, -cy);

  // 1. Offset ink drop shadow (classic 1950s print look)
  drawCuteBurstPath(ctx, cx + 6, cy + 9, 158, 114, spec.points, spec.puffy);
  ctx.fillStyle = spec.outline;
  ctx.fill();

  // 2. Main burst fill gradient
  drawCuteBurstPath(ctx, cx, cy, 158, 114, spec.points, spec.puffy);
  const grad = ctx.createRadialGradient(cx - 24, cy - 28, 16, cx, cy, 162);
  grad.addColorStop(0, spec.fill);
  grad.addColorStop(1, spec.fill2);
  ctx.fillStyle = grad;
  ctx.fill();

  // 3. Subtle 1950s Ben-Day halftone dots clipped inside the burst
  ctx.save();
  ctx.clip();
  ctx.fillStyle = spec.dotColor;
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

  // 4. Clean cute charcoal-ink outline
  drawCuteBurstPath(ctx, cx, cy, 158, 114, spec.points, spec.puffy);
  ctx.lineWidth = 10;
  ctx.lineJoin = 'round';
  ctx.strokeStyle = spec.outline;
  ctx.stroke();

  // Soft white inner rim highlight for extra cuteness
  drawCuteBurstPath(ctx, cx, cy, 146, 105, spec.points, spec.puffy);
  ctx.lineWidth = 4;
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.55)';
  ctx.stroke();
  ctx.restore();

  // 5. Little cute decorative 4-point sparkles around the burst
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
    ctx.strokeStyle = spec.outline;
    ctx.stroke();
    ctx.restore();
  };
  drawMiniStar(68, 72, 18, '#fff7ae');
  drawMiniStar(w - 64, 82, 15, '#ffffff');
  drawMiniStar(w - 80, h - 66, 13, '#fff7ae');

  // 6. Bold, rounded, slightly tilted retro comic lettering
  ctx.save();
  ctx.translate(cx, cy + 4);
  ctx.rotate(-0.07);
  const fontSize = spec.text.length > 7 ? 70 : (spec.text.length > 5 ? 84 : 96);
  ctx.font = `900 ${fontSize}px "Arial Rounded MT Bold", "Nunito", "Fredoka", "Trebuchet MS", system-ui, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';

  // Extruded dark comic text shadow
  ctx.fillStyle = spec.outline;
  ctx.fillText(spec.text, 5, 7);

  // Thick dark outer ink stroke
  ctx.lineWidth = 18;
  ctx.strokeStyle = spec.outline;
  ctx.strokeText(spec.text, 0, 0);

  // Crisp inner cream border (if colored text) or subtle sheen
  if (spec.textFill !== '#ffffff' && spec.textFill !== '#fffdf5') {
    ctx.lineWidth = 7;
    ctx.strokeStyle = '#fffdf5';
    ctx.strokeText(spec.text, 0, 0);
  }

  ctx.fillStyle = spec.textFill;
  ctx.fillText(spec.text, 0, 0);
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
  ctx.fillStyle = '#ffe45e';
  ctx.fill();
  ctx.lineWidth = 8;
  ctx.lineJoin = 'round';
  ctx.strokeStyle = '#1e2230';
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

  // Cute puffy cartoon cloud
  const blobs = [
    [64, 66, 30],
    [42, 68, 22],
    [86, 68, 22],
    [52, 48, 22],
    [76, 48, 22],
  ];

  // Outline pass
  ctx.fillStyle = '#1e2230';
  for (const [x, y, r] of blobs) {
    ctx.beginPath();
    ctx.arc(x, y, r + 6, 0, Math.PI * 2);
    ctx.fill();
  }
  // Soft cream-white fill pass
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
  ctx.strokeStyle = '#1e2230';
  ctx.stroke();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class ComicFxSystem {
  constructor(scene) {
    this.scene = scene;
    this.active = [];

    // Pre-generate all retro comic badge textures once
    this.calloutMaterials = new Map();
    for (const [key, spec] of Object.entries(CALLOUT_STYLES)) {
      const tex = createCalloutTexture(spec);
      this.calloutMaterials.set(key, {
        spec,
        texture: tex,
      });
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

  spawnImpact(worldPos, { isKo = false, teamColor = 0xff6b8b } = {}) {
    const hitKeys = ['YUKO', 'WAZA_ARI', 'POW', 'KIAI', 'BOP'];
    const key = isKo ? 'IPPON' : hitKeys[Math.floor(Math.random() * hitKeys.length)];
    const entry = this.calloutMaterials.get(key);
    const s = entry.spec.scale;

    // 1. Main 1950s retro comic callout starburst popping above impact
    const burstPos = worldPos.clone().add(new THREE.Vector3(
      (Math.random() - 0.5) * 0.2,
      isKo ? 1.55 : 1.38,
      0.18,
    ));
    this._spawnSprite(entry.texture, burstPos, {
      baseScaleX: s * 1.48,
      baseScaleY: s * 0.92,
      vel: new THREE.Vector3(0, isKo ? 1.15 : 0.85, 0),
      drag: 2.8,
      duration: isKo ? 1.15 : 0.78,
      initialRot: (Math.random() - 0.5) * 0.24,
      renderOrder: isKo ? 30 : 25,
    });

    // 2. Cute radial cartoon sparkles, comic puffs & pastel impact dots
    const count = isKo ? 11 : 6;
    const pastelPalette = [0xffe45e, 0xff8fab, 0x8be9fd, 0xffffff, teamColor];

    for (let i = 0; i < count; i++) {
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.4;
      const speed = (isKo ? 2.4 : 1.7) + Math.random() * 1.1;
      const up = 1.2 + Math.random() * 1.4;
      const kind = i % 3;
      const tex = kind === 0 ? this.starTex : (kind === 1 ? this.puffTex : this.dotTex);
      const pSize = kind === 0 ? 0.36 : (kind === 1 ? 0.42 : 0.22);
      const tint = kind === 2 ? pastelPalette[i % pastelPalette.length] : 0xffffff;

      this._spawnSprite(tex, worldPos.clone().add(new THREE.Vector3(0, 0.92, 0.12)), {
        baseScaleX: pSize * (isKo ? 1.25 : 1.0),
        baseScaleY: pSize * (isKo ? 1.25 : 1.0),
        vel: new THREE.Vector3(Math.cos(angle) * speed, up, Math.sin(angle) * speed * 0.7),
        gravity: 3.4,
        drag: 2.2,
        duration: (isKo ? 0.78 : 0.55) + Math.random() * 0.18,
        tint,
        spin: (Math.random() - 0.5) * 6.0,
        initialRot: Math.random() * Math.PI * 2,
        renderOrder: 18,
      });
    }
  }

  spawnDefense(worldPos, type = 'block') {
    const key = type === 'dodge' ? 'SWISH' : 'BLOCK';
    const entry = this.calloutMaterials.get(key);
    const s = entry.spec.scale;

    const burstPos = worldPos.clone().add(new THREE.Vector3(
      (Math.random() - 0.5) * 0.2,
      1.32,
      0.16,
    ));
    this._spawnSprite(entry.texture, burstPos, {
      baseScaleX: s * 1.42,
      baseScaleY: s * 0.88,
      vel: new THREE.Vector3(0, 0.7, 0),
      drag: 3.0,
      duration: 0.68,
      initialRot: (Math.random() - 0.5) * 0.2,
      renderOrder: 22,
    });

    // 4 cute little comic cloud puffs
    for (let i = 0; i < 4; i++) {
      const angle = (Math.PI * 2 * i) / 4 + Math.random() * 0.6;
      const speed = 1.2 + Math.random() * 0.6;
      this._spawnSprite(this.puffTex, worldPos.clone().add(new THREE.Vector3(0, 0.85, 0.1)), {
        baseScaleX: 0.34,
        baseScaleY: 0.34,
        vel: new THREE.Vector3(Math.cos(angle) * speed, 0.8 + Math.random() * 0.5, Math.sin(angle) * speed * 0.6),
        gravity: 1.6,
        drag: 3.2,
        duration: 0.48 + Math.random() * 0.12,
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

      // Physics step
      fx.vel.y -= fx.gravity * dt;
      const damp = Math.exp(-fx.drag * dt);
      fx.vel.multiplyScalar(damp);
      fx.sprite.position.addScaledVector(fx.vel, dt);
      fx.mat.rotation += fx.spin * dt;

      // Juicy cartoon spring-overshoot pop-in (0..0.18), hold (0.18..0.72), crisp fade/shrink (0.72..1.0)
      let scaleMul = 1.0;
      let opacity = 1.0;
      if (t < 0.18) {
        const u = t / 0.18;
        // Overshoot curve up to 1.24x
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
