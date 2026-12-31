import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  // For "npm run dev": API requests go to the running Docker stack.
  server: { port: 3000, proxy: { '/api': process.env.API_PROXY || 'http://localhost:8080' } },
  build: { rollupOptions: { output: { manualChunks: { charts: ['recharts'], map: ['leaflet'] } } } },
  test: { globals: true, environment: 'jsdom', setupFiles: ['./tests/setup.js'], include: ['tests/**/*.test.{js,jsx}'], testTimeout: 15000 },
});
