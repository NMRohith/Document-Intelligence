import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // Requests to /api/... are forwarded to FastAPI. The browser only ever talks to
    // localhost:5173, so no CORS setup is needed on the backend.
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
});
