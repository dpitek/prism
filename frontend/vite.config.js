import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import basicSsl from '@vitejs/plugin-basic-ssl';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const frontendPort = parseInt(env.VITE_PORT || process.env.VITE_PORT || '3000', 10);
  const apiBase = env.VITE_API_BASE_URL || 'http://localhost:8000';

  return {
    plugins: [
      react(),
      basicSsl(),   // auto-generates a self-signed cert for HTTPS
    ],
    server: {
      port: frontendPort,
      strictPort: false,
      https: true,
      proxy: {
        // Requests proxied to backend over HTTPS (self-signed — secure: false skips cert validation internally)
        '/api':    { target: apiBase, changeOrigin: true, secure: false },
        '/auth':   { target: apiBase, changeOrigin: true, secure: false },
        '/health': { target: apiBase, changeOrigin: true, secure: false },
      },
    },
  };
});
