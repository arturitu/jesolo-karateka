# Jesolo Karateka — 3D Animated Three.js + Vite

Proyecto **vanilla Three.js + Vite** con un karateka chibi 3D generado de forma procedural en Python (`.glb` con 15 bones, skinning y 16 animaciones esqueléticas) sincronizado con un atlas 4×4 de expresiones faciales.

## Características

- **Generación procedural de `.glb` desde Python** (`scripts/`):
  - `scripts/glb_builder.py` — Exportador glTF 2.0 / GLB binario en Python puro.
  - `scripts/karateka_mesh.py` — Geometría low-poly (~5k tris) y rig compacto de 15 bones optimizado para renderizar cientos de instancias animadas en GPU.
  - `scripts/karateka_animations.py` — 16 clips de animación esquelética correspondientes a las 16 poses y expresiones.
  - `scripts/prepare_expressions.py` — Normaliza y añade margen transparente al sprite sheet 4×4 (`assets/expressions_raw.png` → `public/textures/expressions.png`) para evitar sangrado UV con mipmapping.
  - `scripts/build_karateka.py` — Genera `public/models/karateka.glb` y `public/models/karateka_manifest.json`.
- **Colores de equipo (Rojo / Azul)** y **arquitectura lista para cientos de instancias** (`src/karateka.js`):
  - `KaratekaTemplate` carga el `.glb` una sola vez y comparte geometrías, `AnimationClip`s, materiales por equipo (`red` / `blue`) y una única textura GPU para el atlas de expresiones.
  - Cada `KaratekaInstance` clona únicamente el esqueleto (`SkeletonUtils.clone`) y controla su expresión facial mediante un uniform `uFaceOffset` en el shader compartido.
- **Demo interactiva Rojo vs Azul**:
  - Haz clic en cualquiera de los dos karatekas (o pulsa **Espacio** / **🎲 Animación Random**) para probar animaciones y expresiones aleatorias.
  - **⚔️ Duelo Random** ejecuta combinaciones emparejadas (ataque vs golpe, bloqueo, burla vs furia, victoria vs derrota, saludo, etc.).
  - **🦴 Bones** muestra el esqueleto de 15 bones en tiempo real.

## Desarrollo local

```bash
# Instalar dependencias
npm install

# Regenerar public/models/karateka.glb y public/textures/expressions.png desde Python
npm run build:model

# Servidor de desarrollo
npm run dev

# Build de producción
npm run build
```
