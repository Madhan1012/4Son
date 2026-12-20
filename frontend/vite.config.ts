import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const frontendPort = Number(process.env.VITE_PORT || 6021);
const apiPort = Number(process.env.VITE_API_PORT || 6020);

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: frontendPort,
    strictPort: true,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${apiPort}`,
        changeOrigin: true,
      },
    },
  },
  build: {
    target: "es2022",
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("monaco-editor") || id.includes("@monaco-editor")) {
            return "monaco";
          }
          if (id.includes("mermaid") || id.includes("cytoscape") || id.includes("dagre") || id.includes("d3-")) {
            return "mermaid";
          }
          if (id.includes("react-markdown") || id.includes("remark-") || id.includes("mdast") || id.includes("micromark")) {
            return "markdown";
          }
          if (id.includes("lucide-react")) {
            return "icons";
          }
          if (id.includes("node_modules/react") || id.includes("node_modules/react-dom") || id.includes("react-router")) {
            return "vendor-react";
          }
        },
      },
    },
  },
});
