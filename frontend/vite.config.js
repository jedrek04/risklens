import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// in development, /api goes to the deployed gateway, which checks the Google sign-in and the access list
const GATEWAY = process.env.RISKLENS_GATEWAY_URL ?? 'https://risklens-web-935079797801.europe-west1.run.app'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': { target: GATEWAY, changeOrigin: true, timeout: 300000, proxyTimeout: 300000 },
    },
  },
  test: { environment: 'node' },
})
