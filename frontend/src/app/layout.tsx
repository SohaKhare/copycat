import type { Metadata } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans, Bricolage_Grotesque, Instrument_Sans } from "next/font/google";
import "./globals.css";

/* IBM Plex: a technical, humanist sans with a matching mono. Fits a product
   about watching and repeating computer work, and avoids the default-Inter look. */
const plexSans = IBM_Plex_Sans({
  variable: "--font-plex-sans",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

const plexMono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin"],
  weight: ["400", "500"],
});

/* Landing page only (see .landing in globals.css). Bricolage Grotesque has
   real character at large sizes (optical size + width axes), Instrument Sans
   keeps body text calm. The app keeps Plex until it is redesigned. */
const landingDisplay = Bricolage_Grotesque({
  variable: "--font-landing-display",
  subsets: ["latin"],
  axes: ["opsz", "wdth"],
});

const landingSans = Instrument_Sans({
  variable: "--font-landing",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: { default: "CopyCat", template: "%s · CopyCat" },
  description:
    "Teach your computer a workflow once by showing it. CopyCat turns the demonstration into a skill you can run by chat or voice.",
};

/** Applies the saved theme before first paint so there is no light flash. */
const THEME_BOOT = `try{var p=localStorage.getItem("copycat-theme");var d=p==="dark"||((p!=="light")&&matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.dataset.theme=d?"dark":"light"}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${plexSans.variable} ${plexMono.variable} ${landingSans.variable} ${landingDisplay.variable} h-full`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOT }} />
      </head>
      <body className="flex min-h-full flex-col bg-cream font-sans text-base text-ink antialiased">
        {children}
      </body>
    </html>
  );
}

