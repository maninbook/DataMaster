import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 로컬 개발: /api → localhost:8000 프록시 (운영은 nginx가 동일 역할)
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
