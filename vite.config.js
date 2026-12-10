import { defineConfig } from 'vite';

export default defineConfig({
  // Relative base so the build works on GitHub Pages (/jesolo-karateka/) and locally
  base: './',
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
  },
});
