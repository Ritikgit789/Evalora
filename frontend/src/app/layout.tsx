import type { Metadata } from "next";
import { Suspense } from "react";
import { Inter, Libre_Baskerville } from "next/font/google";
import "./globals.css";
import { ClipboardList, HelpCircle, Bell } from "lucide-react";
import Sidebar from "../components/Sidebar";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const baskerville = Libre_Baskerville({
  subsets: ["latin"],
  weight: ["400", "700"],
  style: ["normal", "italic"],
  variable: "--font-serif",
});

export const metadata: Metadata = {
  title: "Evalora — Automated Answer Evaluation",
  description: "AI Assessment Extraction & Side-by-Side Answer Mapping",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${inter.variable} ${baskerville.variable}`}>
      <body className={inter.className}>
        <div className="app-container">
          <Suspense fallback={<aside className="sidebar" />}>
            <Sidebar />
          </Suspense>

          <main className="main-area">
            <header className="topbar">
              <div className="topbar-left">
                <div className="breadcrumb">
                  <ClipboardList size={15} />
                  <span>EVALORA · WORKBOOK GRADER</span>
                </div>
              </div>
              <div className="topbar-right">
                <button className="icon-btn" aria-label="Help"><HelpCircle size={18} /></button>
                <button className="icon-btn" aria-label="Notifications"><Bell size={18} /><span className="badge"></span></button>
                <div className="user-profile">
                  <div className="avatar">MR</div>
                  <span className="user-name">Madhur Rastogi</span>
                </div>
              </div>
            </header>

            <div className="content-scroll">
              {children}
            </div>
          </main>
        </div>
      </body>
    </html>
  );
}
