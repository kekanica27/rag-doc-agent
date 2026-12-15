import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const api = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  // In development the page runs on Vite's port and API calls are passed on to FastAPI.
  server: { proxy: { "/documents": api, "/agent": api } },
});
