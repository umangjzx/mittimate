import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "Crop Health Platform",
  description:
    "AI-based Crop Health Monitoring & Intelligent Intercropping Recommendation System. " +
    "Satellite-powered agricultural intelligence for farmers, officers, and agri-businesses.",
  keywords: ["crop health", "satellite", "NDVI", "intercropping", "agricultural AI"],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className={`${inter.variable} font-sans bg-surface text-slate-100 antialiased`}>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
