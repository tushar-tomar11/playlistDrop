import type { Metadata } from "next";
import { IBM_Plex_Mono, Space_Grotesk, Yatra_One } from "next/font/google";
import { Providers } from "@/components/providers";
import "./globals.css";

const yatraOne = Yatra_One({
  variable: "--font-display",
  weight: "400",
  subsets: ["latin"],
});

const spaceGrotesk = Space_Grotesk({
  variable: "--font-sans",
  subsets: ["latin"],
});

const ibmPlexMono = IBM_Plex_Mono({
  variable: "--font-mono",
  weight: ["400", "500", "600"],
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "PlaylistDrop — Retro Indian Cassette Edition",
  description: "One link. Every track. 1980s–90s Hi-Fi Stereo Cassette Deck Edition.",
};

const themeScript = `(function(){try{var t=localStorage.getItem("pd-theme");var d=t==="dark"||(t!=="light"&&window.matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.classList.toggle("dark",d);}catch(e){}})();`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${yatraOne.variable} ${spaceGrotesk.variable} ${ibmPlexMono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="flex min-h-full flex-col">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
