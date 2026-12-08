import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'
import { brandCopy } from './src/config/brandCopy'

const apiProxy = {
  '/api': { target: process.env.SKILLEXPIRY_API_TARGET ?? 'http://127.0.0.1:8000', changeOrigin: false },
}

export default defineConfig({
  plugins: [
    react(),
    tailwind(),
    {
      name: 'still-skilled-metadata',
      transformIndexHtml() {
        return [
          { tag: 'title', children: brandCopy.title },
          { tag: 'meta', attrs: { name: 'application-name', content: brandCopy.name } },
          { tag: 'meta', attrs: { name: 'description', content: brandCopy.currentDescription } },
          { tag: 'meta', attrs: { property: 'og:type', content: 'website' } },
          { tag: 'meta', attrs: { property: 'og:site_name', content: brandCopy.name } },
          { tag: 'meta', attrs: { property: 'og:title', content: brandCopy.title } },
          { tag: 'meta', attrs: { property: 'og:description', content: brandCopy.currentDescription } },
          { tag: 'meta', attrs: { name: 'twitter:card', content: 'summary' } },
        ]
      },
    },
  ],
  server: { proxy: apiProxy },
  preview: { proxy: apiProxy },
})
