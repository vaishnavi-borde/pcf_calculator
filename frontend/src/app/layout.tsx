import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";
import { PreferencesProvider, THEME_INIT_SCRIPT } from "@/lib/preferences";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });

export const metadata: Metadata = {
  title: "PCF Calculator — Product Carbon Footprint AI Consultant",
  description: "Product Carbon Footprint Intelligence - AI powered sustainability workspace.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className={`${inter.variable} font-sans antialiased bg-background text-foreground min-h-screen selection:bg-primary selection:text-primary-foreground transition-colors duration-150`}>
        <PreferencesProvider>
          <AuthProvider>
            {children}
          </AuthProvider>
        </PreferencesProvider>
      </body>
    </html>
  );
}
