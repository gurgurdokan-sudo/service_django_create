import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  base: '/static/public-home/',
  plugins: [react(), tailwindcss()],
  server: {
    origin: 'http://localhost:5173',
    cors: true,
  },
  build: {
    rollupOptions: {
      input: "./src/main.jsx",
    },
    outDir: "dist",   // ← rollupOptions の外に置く
  },
});
