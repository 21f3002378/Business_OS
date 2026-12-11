/// <reference types="vitest/config" />
import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  // Flask in development. 127.0.0.1, not localhost: Node may resolve localhost to IPv6,
  // while `flask run` listens on IPv4 only.
  const backend = env.BACKEND_URL || 'http://127.0.0.1:5000'

  return {
    plugins: [vue()],
    resolve: {
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
    },
    server: {
      port: 5173,
      // The app and the API share one origin, so the session cookie just works (D5)
      proxy: {
        '/api': backend,
        '/apidoc': backend,
      },
    },
    test: {
      environment: 'jsdom',
      include: ['tests/**/*.test.js'],
      setupFiles: ['tests/setup.js'],
      restoreMocks: true,
      unstubGlobals: true,
    },
  }
})
