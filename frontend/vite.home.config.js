import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: '/static/public-home/',
  build: {
    // このフォルダはホーム専用にする。既存業務用の出力先と共有しない。
    outDir: '../static/public-home',
    emptyOutDir: true,
    cssCodeSplit: false,
    rollupOptions: {
      input: './src/home.jsx',
      output: {
        entryFileNames: 'assets/home.js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: (asset) => {
          const names = asset.names ?? (asset.name ? [asset.name] : []);
          return names.some((name) => name.endsWith('.css'))
            ? 'assets/home.css'
            : 'assets/[name]-[hash][extname]';
        },
      },
    },
  },
});