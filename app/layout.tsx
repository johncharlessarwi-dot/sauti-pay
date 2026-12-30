import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SAUTI PAY — Accessible voice-first payments demo",
  description: "An accessible, bilingual voice-first transaction system prototype. Sandbox simulations only."
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>
        <script src="/christmas-theme/christmas-theme.js" defer />{children}</body></html>;
}