import { defineConfig } from 'vite'
export default defineConfig({
  base: './',
  build: {
    outDir: '../quoterowcheck/static',
    emptyOutDir: true,
    assetsInlineLimit: 0,
  },
  server: {
    host: '127.0.0.1',
    proxy: { '/api': 'http://127.0.0.1:8765' },
  },
})
