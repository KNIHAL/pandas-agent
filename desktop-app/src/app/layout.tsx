import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Geist, Geist_Mono, Instrument_Serif } from "next/font/google";
import "./globals.css";
import RuntimeBoot from "@/components/RuntimeBoot";
import { Sidebar } from "@/components/sidebar/Sidebar";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

const display = Instrument_Serif({
  variable: "--font-instrument",
  subsets: ["latin"],
  weight: "400",
});

export const metadata: Metadata = {
  title: "Causly Analyst",
  description: "Local-first AI data analyst",
};

// Sets the theme before first paint so there is no light/dark flash.
const themeScript = `try{document.documentElement.dataset.theme=localStorage.getItem("causly-theme")||"light"}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} ${display.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="flex h-full overflow-hidden">
        <RuntimeBoot>
          <Sidebar />

          <main className="min-w-0 flex-1 overflow-hidden">{children}</main>
        </RuntimeBoot>
      </body>
    </html>
  );
}
