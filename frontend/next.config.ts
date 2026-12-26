import type { NextConfig } from "next";

// Same-site API proxy: when BACKEND_ORIGIN (or NEXT_PUBLIC_API_URL) is set, the
// browser can call /api/v1/* on the frontend origin and Next.js forwards it to
// the backend. This keeps the pd_session cookie first-party, so Safari and other
// browsers that block third-party cookies keep working.
function backendOrigin(): string {
  return (process.env.BACKEND_ORIGIN || process.env.NEXT_PUBLIC_API_URL || "")
    .trim()
    .replace(/\/+$/, "");
}

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    const origin = backendOrigin();
    if (!origin || !/^https?:\/\//.test(origin)) return [];
    return [
      {
        source: "/api/v1/:path*",
        destination: `${origin}/api/v1/:path*`,
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },
};

export default nextConfig;
