import type { NextConfig } from "next";

const isVercel = process.env.VERCEL === "1";

const nextConfig: NextConfig = {
  ...(isVercel ? {} : { output: "standalone" as const }),
  async rewrites() {
    // On Vercel, top-level vercel.json routes /api/* directly to the backend service.
    // Locally (next dev without Vercel proxy), proxy /api/* to the local Uvicorn backend.
    if (isVercel) {
      return [];
    }
    return [
      {
        source: "/api/:path*",
        destination: "http://127.0.0.1:8000/api/:path*",
      },
    ];
  },
};

export default nextConfig;
