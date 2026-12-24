import { defineConfig } from "vite";

export default defineConfig(({ command }) => ({
  base: "./",
  server: { port: 5180, strictPort: true },
  build: {
    target: "es2023",
    chunkSizeWarningLimit: 4000,
    // gallery.html is a tool for looking at models; players never get it.
    rollupOptions: { input: command === "serve" ? ["index.html", "gallery.html"] : ["index.html"] },
  },
}));
