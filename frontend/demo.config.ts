import { defineConfig } from 'vite'
export default defineConfig({
  publicDir: false,
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    outDir: '../build/demo',
    emptyOutDir: true,
    lib: {
      entry: 'src/demo.tsx',
      name: 'QuoteRowCheckDemo',
      formats: ['iife'],
      fileName: () => 'demo.js',
      cssFileName: 'demo',
    },
    minify: true,
    cssCodeSplit: false,
  },
})
