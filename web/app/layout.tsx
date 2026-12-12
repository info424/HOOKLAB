import type { Metadata, Viewport } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import "./globals.css";
import { fitBootScript } from "@/lib/fitMode";

const body = Inter({ variable: "--font-body", subsets: ["latin", "latin-ext"] });
const display = Space_Grotesk({ variable: "--font-display", subsets: ["latin", "latin-ext"] });

export const metadata: Metadata = {
  title: "HOOKLAB",
  description: "Găsește hook-ul piesei, transformă-l în variante video scurte cu scor și postează câștigătoarea.",
};

export const viewport: Viewport = { themeColor: "#0a0a0a" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // suppressHydrationWarning: the boot script may add class "fit" before React hydrates (v2 H)
    <html lang="ro" className={`${body.variable} ${display.variable} antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: fitBootScript }} />
      </head>
      <body className="min-h-dvh bg-ink text-white">{children}</body>
    </html>
  );
}
