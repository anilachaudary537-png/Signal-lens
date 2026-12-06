import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  root: "live",
  base: "/live/",
  plugins: [react()],
  build: {
    outDir: "../dist/live",
    emptyOutDir: true,
    sourcemap: false
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:4321",
        changeOrigin: false
      },
      "/assets": {
        target: "http://127.0.0.1:4321",
        changeOrigin: false
      }
    }
  }
});
