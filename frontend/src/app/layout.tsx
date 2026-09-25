import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import Sidebar from "@/components/Sidebar";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "PCF Sustainability Expert AI",
  description: "Enterprise AI for Product Carbon Footprint calculations",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className={`${inter.className} min-h-screen bg-background text-foreground antialiased`}>
        <div className="flex h-screen overflow-hidden">
          {/* ChatGPT-style Sidebar */}
          <Sidebar />
          
          {/* Main Content */}
          <main className="flex-1 flex flex-col h-full relative">
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
