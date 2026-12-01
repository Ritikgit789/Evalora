"use client";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { LayoutDashboard, Users, FileText, ClipboardList, Clock } from "lucide-react";

const NAV_ITEMS = [
  { label: "Home", href: "/coming-soon?section=home", key: "home", icon: LayoutDashboard },
  { label: "My Classroom", href: "/coming-soon?section=classroom", key: "classroom", icon: Users },
  { label: "Assignments", href: "/coming-soon?section=assignments", key: "assignments", icon: FileText },
  { label: "Exams", href: "/", key: "exams", icon: ClipboardList },
  { label: "My Library", href: "/coming-soon?section=library", key: "library", icon: Clock },
];

export default function Sidebar() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const activeSection = pathname === "/" ? "exams" : searchParams.get("section") || "";

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <Link href="/" className="logo-container" style={{ textDecoration: "none", color: "inherit" }}>
          <span className="logo-wordmark">
            <span className="logo-dropcap">E</span>valora
          </span>
        </Link>
        <Link href="/coming-soon?section=toolkit" className="toolkit-btn" style={{ textDecoration: "none" }}>
          <span className="sparkle-icon">✦</span> AI Teacher&apos;s Toolkit
        </Link>
      </div>

      <nav className="sidebar-nav">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeSection === item.key;
          return (
            <Link
              key={item.key}
              href={item.href}
              className={`nav-item ${isActive ? "active" : ""}`}
            >
              <Icon size={17} /> {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <div className="school-info">
          <div className="school-logo">EV</div>
          <div className="school-details">
            <span className="school-name">Evalora Workspace</span>
            <span className="school-location">Teacher Beta v1</span>
          </div>
        </div>
      </div>
    </aside>
  );
}
