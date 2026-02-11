const path = require("path");

/** @type {import('next').NextConfig} */

const nextConfig = {
  turbopack: {
    root: path.resolve(__dirname),
  },
  output: "standalone",
  images: {
    remotePatterns: [],
    unoptimized: false,
  },
  async headers() {
    return [
      {
        source: "/_next/static/:path*",
        headers: [
          {
            key: "Cache-Control",
            value: "public, max-age=31536000, immutable",
          },
        ],
      },
      {
        source: "/static/:path*",
        headers: [
          {
            key: "Cache-Control",
            value: "public, max-age=86400, stale-while-revalidate=3600",
          },
        ],
      },
    ];
  },
};

// Optional: run with ANALYZE=true npm run build to enable bundle analyzer
if (process.env.ANALYZE === "true") {
  try {
    const withBundleAnalyzer = require("@next/bundle-analyzer")({ enabled: true });
    module.exports = withBundleAnalyzer(nextConfig);
  } catch (_) {
    module.exports = nextConfig;
  }
} else {
  module.exports = nextConfig;
}
