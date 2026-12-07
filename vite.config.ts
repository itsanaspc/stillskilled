import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

const apiProxy = {
  '/api': { target: process.env.SKILLEXPIRY_API_TARGET ?? 'http://127.0.0.1:8000', changeOrigin: false },
}

export default defineConfig({
  plugins: [react(), tailwind()],
  server: { proxy: apiProxy },
  preview: { proxy: apiProxy },
})
