import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Thai Creator Intelligence",
    short_name: "Creator Intel",
    description: "Find Thai creators, their brand collaborations and campaign matches.",
    start_url: "/",
    scope: "/",
    display: "standalone",
    orientation: "any",
    background_color: "#f8fafc",
    theme_color: "#4f46e5",
    categories: ["business", "productivity"],
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Search creators", url: "/creators", icons: [{ src: "/icons/icon-192.png", sizes: "192x192" }] },
      { name: "Campaigns", url: "/campaigns", icons: [{ src: "/icons/icon-192.png", sizes: "192x192" }] },
    ],
  };
}
