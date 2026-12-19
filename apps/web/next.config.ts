import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  async redirects() {
    return [
      { source: "/dashboard", destination: "/saathi/dashboard", permanent: true },
      { source: "/profiles/:path*", destination: "/saathi/profiles/:path*", permanent: true },
    ];
  },
};

export default nextConfig;
