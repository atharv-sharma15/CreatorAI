import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: "CreatorPay AI — Brand Deal & Payment Follow-Up Tracker",
  description:
    "Track brand collaborations, monitor pending and overdue payments, and send human-approved AI follow-ups via Email or WhatsApp.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
