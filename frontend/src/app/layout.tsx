import type { Metadata } from "next";
import { Geist_Mono, Inter } from "next/font/google";
import "./globals.css";

/* Body and UI (DESIGN.md §8) */
const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

/* Monospace — code snippets, timestamps, stage numbers */
const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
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
      className={`${inter.variable} ${geistMono.variable} h-full`}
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

