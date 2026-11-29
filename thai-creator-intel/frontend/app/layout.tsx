import type { Metadata } from "next";
import AuthGate from "@/components/AuthGate";
import Nav from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "Thai Creator Intelligence",
  description: "Thailand creator discovery, brand relationships and marketing opportunities",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthGate>
          <div className="flex min-h-screen flex-col lg:flex-row">
            <Nav />
            <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
          </div>
        </AuthGate>
      </body>
    </html>
  );
}
