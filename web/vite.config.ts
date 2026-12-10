import { defineConfig } from "vite";

// base "./" permite publicar la web en cualquier subcarpeta (p. ej. GitHub Pages: usuario.github.io/repo/).
export default defineConfig({
  base: "./",
  worker: { format: "es" },
  build: { target: "es2022", chunkSizeWarningLimit: 6000 },
  optimizeDeps: { exclude: ["pyodide"] },
});
