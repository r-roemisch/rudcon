import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// For working on the screens: `npm run dev` serves them on 127.0.0.1:5173 and passes /api
// to Rudcon on :8000, started with `uv run rudcon serve --dev`.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8000" },
    // The X counting reads the server's list of top-level domains (src/pieces.ts).
    fs: { allow: [".", "../src/rudcon/x_tlds.txt"] },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
