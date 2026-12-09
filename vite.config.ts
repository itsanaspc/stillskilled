import { defineConfig, type PreviewServer, type ViteDevServer } from 'vite'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'
import { brandCopy } from './src/config/brandCopy'

const privateDirectories = ['backend', '.git', '.qa', '.research-exports', '.aws', '.agents', '.codex', '.vscode', 'test-results', 'playwright-report']
const privateFile = /^(?:\.env(?:\..*)?|.*\.(?:crt|key|pem|pfx|sqlite3?|log)(?:-(?:journal|shm|wal))?)$/

const apiProxy = {
  '/api': { target: process.env.SKILLEXPIRY_API_TARGET ?? 'http://127.0.0.1:8000', changeOrigin: false },
}

function protectPrivateFiles(server: ViteDevServer | PreviewServer) {
  server.middlewares.use((request, response, next) => {
    let path: string
    try {
      path = decodeURIComponent((request.url ?? '').split('?')[0]).toLowerCase()
    } catch {
      response.statusCode = 400
      response.end()
      return
    }
    const segments = path.replaceAll('\\', '/').split('/').map((segment) => segment.replace(/[ .]+$/, ''))
    if (segments.some((segment) => privateDirectories.includes(segment) || privateFile.test(segment))) {
      response.statusCode = 403
      response.setHeader('Cache-Control', 'no-store')
      response.end('Private application files are unavailable.')
      return
    }
    next()
  })
}

export default defineConfig({
  plugins: [
    react(),
    tailwind(),
    {
      name: 'stillskilled-private-file-boundary',
      configureServer: protectPrivateFiles,
      configurePreviewServer: protectPrivateFiles,
    },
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
  server: {
    proxy: apiProxy,
    fs: { deny: ['.env', '.env.*', '*.{crt,key,pem,pfx,sqlite,sqlite3,log}', ...privateDirectories.map((directory) => '**/' + directory + '/**')] },
  },
  preview: { proxy: apiProxy },
  build: { sourcemap: false },
})
