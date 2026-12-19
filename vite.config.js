import { fileURLToPath } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig(({ mode }) => {
  // Django reads the manifest once at startup, so `npm run watch` keeps file names fixed.
  const name = mode === 'production' ? '[name]-[hash]' : '[name]'
  return {
    root: 'frontend',
    base: '/static/',
    plugins: [vue()],
    build: {
      manifest: 'manifest.json',
      emptyOutDir: true,
      rolldownOptions: {
        input: fileURLToPath(new URL('./frontend/src/main.js', import.meta.url)),
        output: {
          entryFileNames: `assets/${name}.js`,
          chunkFileNames: `assets/${name}.js`,
          assetFileNames: `assets/${name}[extname]`,
        },
      },
    },
  }
})
