import type { Metadata } from "next";
import "../styles/globals.css";

export const metadata: Metadata = {
  title: "Wraith – Strategic Decision Intelligence",
  description: "Game theory analysis for competitive scenarios",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-background text-foreground antialiased">
        {children}
      </body>
    </html>
  );
}
