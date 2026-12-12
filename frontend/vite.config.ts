import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Saat `npm run dev`, permintaan /api diteruskan ke backend FastAPI di port 8000.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": { target: "http://localhost:8000", changeOrigin: true } } },
});
