import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';

export const TEAM_COLORS = {
  red: 0xe62929,
  blue: 0x1f66eb,
};

/**
 * Shared template loaded once from karateka.glb + manifest.
 * Architected for spawning 2 or hundreds of skinned instances efficiently:
 * - Geometries, AnimationClips, and the 4x4 expressions GPU texture are shared.
 * - Team-colored materials (red / blue) are cached and reused across instances.
 * - Per-instance facial expressions use a shared shader program + vec2 uniform.
 */
export class KaratekaTemplate {
  constructor(gltf, manifest) {
    this.gltf = gltf;
    this.manifest = manifest;
    this.clipsById = new Map();
    this.metaById = new Map();
    this.teamMaterialCache = new Map();
    this.baseTeamMaterial = null;
    this.baseFaceMaterial = null;

    for (const clip of gltf.animations) {
      this.clipsById.set(clip.name, clip);
    }
    for (const item of manifest.animations) {
      this.metaById.set(item.id, item);
    }

    // Locate base materials so we can share them cleanly across instances
    gltf.scene.traverse((obj) => {
      if (!obj.isMesh) return;
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const mat of mats) {
        if (mat.name === 'Mat_TeamColor' && !this.baseTeamMaterial) {
          this.baseTeamMaterial = mat;
        } else if (mat.name === 'Mat_GiWhite') {
          mat.roughness = 1.0;
          mat.metalness = 0.0;
          mat.emissive.setHex(0xffffff);
          mat.emissiveIntensity = 0.16;
        } else if (mat.name === 'Mat_Face' && !this.baseFaceMaterial) {
          this.baseFaceMaterial = mat;
          if (mat.map) {
            mat.map.colorSpace = THREE.SRGBColorSpace;
            mat.map.generateMipmaps = true;
            mat.map.minFilter = THREE.LinearMipmapLinearFilter;
            mat.map.magFilter = THREE.LinearFilter;
            mat.map.needsUpdate = true;
          }
          mat.transparent = true;
          mat.depthWrite = false;
          mat.polygonOffset = true;
          mat.polygonOffsetFactor = -1;
        }
      }
    });
  }

  static async load(baseUrl = './') {
    const loader = new GLTFLoader();
    const [gltf, manifest] = await Promise.all([
      loader.loadAsync(`${baseUrl}models/karateka.glb`),
      fetch(`${baseUrl}models/karateka_manifest.json`).then((r) => r.json()),
    ]);
    return new KaratekaTemplate(gltf, manifest);
  }

  getTeamMaterial(colorKeyOrHex) {
    const hex = typeof colorKeyOrHex === 'string'
      ? (TEAM_COLORS[colorKeyOrHex] ?? TEAM_COLORS.red)
      : colorKeyOrHex;

    if (!this.teamMaterialCache.has(hex)) {
      const mat = this.baseTeamMaterial.clone();
      mat.color.setHex(hex);
      mat.roughness = 1.0;
      mat.metalness = 0.0;
      // Soft self-illumination for a bright, near-unlit matte chibi finish
      mat.emissive.setHex(hex);
      mat.emissiveIntensity = 0.22;
      this.teamMaterialCache.set(hex, mat);
    }
    return this.teamMaterialCache.get(hex);
  }

  createFaceMaterial(faceOffsetUniform) {
    const mat = this.baseFaceMaterial.clone();
    // Reuse the exact same GPU texture from the template
    mat.map = this.baseFaceMaterial.map;
    mat.roughness = 1.0;
    mat.metalness = 0.0;
    mat.emissive.setHex(0x000000);
    mat.emissiveIntensity = 0.0;
    mat.transparent = true;
    mat.depthWrite = false;
    mat.alphaTest = 0.02;
    mat.customProgramCacheKey = () => 'karateka-face-atlas-v1';
    mat.onBeforeCompile = (shader) => {
      shader.uniforms.uFaceOffset = faceOffsetUniform;
      shader.fragmentShader =
        'uniform vec2 uFaceOffset;\n' +
        shader.fragmentShader.replace(
          '#include <map_fragment>',
          `
          #ifdef USE_MAP
            vec4 sampledDiffuseColor = texture2D( map, vMapUv + uFaceOffset );
            diffuseColor *= sampledDiffuseColor;
          #endif
          `,
        );
    };
    return mat;
  }

  spawn({ team = 'red', name = 'Karateka' } = {}) {
    return new KaratekaInstance(this, { team, name });
  }
}

/**
 * A single animated karateka instance with independent AnimationMixer,
 * team color, facial expression tile, and optional SkeletonHelper.
 */
export class KaratekaInstance {
  constructor(template, { team = 'red', name = 'Karateka' } = {}) {
    this.template = template;
    this.team = team;
    this.name = name;
    this.currentAnimId = 'idle';
    this.faceOffsetUniform = { value: new THREE.Vector2(0, 0) };

    // Properly clone skinned mesh + independent bone hierarchy
    this.root = SkeletonUtils.clone(template.gltf.scene);
    this.root.name = name;
    this.root.userData.karateka = this;

    this.faceMaterial = template.createFaceMaterial(this.faceOffsetUniform);
    this.teamMeshes = [];

    this.root.traverse((obj) => {
      obj.userData.karateka = this;
      if (!obj.isMesh) return;
      obj.castShadow = true;
      obj.receiveShadow = true;
      obj.frustumCulled = false;

      if (Array.isArray(obj.material)) {
        obj.material = obj.material.map((m) => this._resolveMaterial(m, obj));
      } else if (obj.material) {
        obj.material = this._resolveMaterial(obj.material, obj);
      }
    });

    this.mixer = new THREE.AnimationMixer(this.root);
    this.actions = new Map();
    for (const [id, clip] of template.clipsById.entries()) {
      this.actions.set(id, this.mixer.clipAction(clip));
    }

    this.skeletonHelper = null;
    this.activeAction = null;

    this.playAnimation('idle', { fadeDuration: 0 });
  }

  _resolveMaterial(mat, mesh) {
    if (mat.name === 'Mat_TeamColor') {
      this.teamMeshes.push(mesh);
      return this.template.getTeamMaterial(this.team);
    }
    if (mat.name === 'Mat_Face') {
      return this.faceMaterial;
    }
    return mat;
  }

  setTeamColor(team) {
    this.team = team;
    const teamMat = this.template.getTeamMaterial(team);
    for (const mesh of this.teamMeshes) {
      if (Array.isArray(mesh.material)) {
        mesh.material = mesh.material.map((m) => (m.name === 'Mat_TeamColor' ? teamMat : m));
      } else if (mesh.material?.name === 'Mat_TeamColor') {
        mesh.material = teamMat;
      }
    }
  }

  setExpression(row, col) {
    const cols = this.template.manifest.grid.cols;
    const rows = this.template.manifest.grid.rows;
    this.faceOffsetUniform.value.set(col / cols, row / rows);
  }

  playAnimation(animId, { fadeDuration = 0.22, syncExpression = true } = {}) {
    const nextAction = this.actions.get(animId);
    if (!nextAction) return null;

    if (this.activeAction && this.activeAction !== nextAction) {
      nextAction.reset();
      nextAction.setEffectiveTimeScale(1);
      nextAction.setEffectiveWeight(1);
      nextAction.play();
      this.activeAction.crossFadeTo(nextAction, fadeDuration, true);
    } else if (!this.activeAction) {
      nextAction.reset().play();
    } else {
      // Restart same clip cleanly if triggered again
      nextAction.reset().play();
    }

    this.activeAction = nextAction;
    this.currentAnimId = animId;

    const meta = this.template.metaById.get(animId);
    if (syncExpression && meta) {
      this.setExpression(meta.row, meta.col);
    }
    return meta;
  }

  playRandomAnimation(excludeCurrent = true) {
    const list = this.template.manifest.animations;
    const pool = excludeCurrent && list.length > 1
      ? list.filter((a) => a.id !== this.currentAnimId)
      : list;
    const choice = pool[Math.floor(Math.random() * pool.length)];
    return this.playAnimation(choice.id);
  }

  setShowBones(visible, scene) {
    if (visible) {
      if (!this.skeletonHelper) {
        this.skeletonHelper = new THREE.SkeletonHelper(this.root);
        this.skeletonHelper.material.linewidth = 2;
        scene.add(this.skeletonHelper);
      }
      this.skeletonHelper.visible = true;
    } else if (this.skeletonHelper) {
      this.skeletonHelper.visible = false;
    }
  }

  update(dt) {
    this.mixer.update(dt);
  }
}
