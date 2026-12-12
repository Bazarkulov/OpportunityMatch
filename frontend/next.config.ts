import type { NextConfig } from "next";

// Static export: `npm run build` writes plain HTML/JS to out/, which the FastAPI backend serves
// in production (one Render service). `npm run dev` works as before.
const nextConfig: NextConfig = { output: "export", trailingSlash: true };
export default nextConfig;
