import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // the page calls /backend/...; Vite forwards it to FastAPI
      '/backend': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/backend/, ''),
      },
    },
  },
})