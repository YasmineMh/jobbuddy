import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// `npm run dev` serves the UI with live reload and forwards /api to the Python server
// (`python3 -m jobradar serve`, 127.0.0.1:8766). `npm run build` writes dist/, which that
// server serves directly, so day to day only the Python process is needed.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: { '/api': 'http://127.0.0.1:8766' },
  },
  build: { outDir: '../src/jobbuddy/web', emptyOutDir: true, sourcemap: false },
})
