import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// `npm run dev` serves the UI on :5173 and forwards /api and /out to the harness
// server started with `HARNESS_UI_TOKEN=dev python3 run.py ui --no-open`.
const harness = 'http://127.0.0.1:8765';

export default defineConfig({
  plugins: [react()],
  build: { outDir: 'dist', emptyOutDir: true, chunkSizeWarningLimit: 900 },
  server: { proxy: { '/api': harness, '/out': harness } },
});
