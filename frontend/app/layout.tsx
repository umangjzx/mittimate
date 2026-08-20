import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "MittiMate",
  description:
    "MittiMate — Satellite-Based Crop Stress Detection & Intercropping Advisor. " +
    "Satellite-powered agricultural intelligence for farmers, officers, and agri-businesses.",
  keywords: ["crop health", "satellite", "NDVI", "intercropping", "agricultural AI", "MittiMate"],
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
