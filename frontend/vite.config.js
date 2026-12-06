import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The FastAPI backend runs on :8000 (uvicorn server:app). In development Vite proxies the API to it;
// in production FastAPI serves the built site from frontend/dist.
const API = process.env.BK_API || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: API, changeOrigin: true }, '/samples': { target: API, changeOrigin: true } },
  },
  build: { outDir: 'dist', assetsDir: 'assets', chunkSizeWarningLimit: 1200 },
})
