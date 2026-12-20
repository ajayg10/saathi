import type { Metadata } from "next";
import { AuthProvider } from "@/lib/auth";
import { SiteNav } from "@/components/site-nav";
import { appFontVars } from "@/lib/fonts";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://main.d16d0xnf86xrxx.amplifyapp.com"),
  title: "Solstice - Winter safety, Saathi and Aasra",
  description:
    "Winter safety for Indian cities: daily elder check-ins (Saathi) and help for people sleeping out in the cold (Aasra).",
  openGraph: {
    title: "Solstice — Winter safety, Saathi and Aasra",
    description:
      "Winter safety for Indian cities: daily elder check-ins (Saathi) and help for people sleeping out in the cold (Aasra).",
    url: "https://main.d16d0xnf86xrxx.amplifyapp.com",
    siteName: "Solstice",
    images: [
      {
        url: "/og-image.jpg",
        width: 1200,
        height: 630,
        alt: "Solstice — Winter safety, Saathi and Aasra",
      },
    ],
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "Solstice — Winter safety, Saathi and Aasra",
    description:
      "Winter safety for Indian cities: daily elder check-ins (Saathi) and help for people sleeping out in the cold (Aasra).",
    images: ["/og-image.jpg"],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={appFontVars}>
      <head>
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&display=swap"
        />
      </head>
      <body className="min-h-screen bg-[var(--background)] text-[var(--foreground)]">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-navy focus:px-4 focus:py-2 focus:font-mono focus:text-sm focus:font-bold focus:text-frost"
        >
          Skip to main content
        </a>
        <AuthProvider>
          <SiteNav />
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
