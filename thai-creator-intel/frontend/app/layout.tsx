import type { Metadata, Viewport } from "next";
import AuthGate from "@/components/AuthGate";
import Nav from "@/components/Nav";
import RegisterSW from "@/components/RegisterSW";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Thai Creator Intelligence", template: "%s · Thai Creator Intelligence" },
  description: "Find Thai creators, their brand collaborations and campaign matches.",
  applicationName: "Creator Intel",
  robots: { index: false, follow: false },
  appleWebApp: { capable: true, title: "Creator Intel", statusBarStyle: "default" },
  icons: { icon: "/icons/icon-192.png", apple: "/icons/apple-touch-icon.png" },
  formatDetection: { telephone: false },
};

export const viewport: Viewport = {
  themeColor: "#4f46e5",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <RegisterSW />
        <AuthGate>
          <div className="flex min-h-dvh flex-col lg:flex-row">
            <Nav />
            <main className="min-w-0 flex-1 p-4 pb-[calc(5rem+env(safe-area-inset-bottom))] sm:p-6 lg:p-8 lg:pb-8">{children}</main>
          </div>
        </AuthGate>
      </body>
    </html>
  );
}
