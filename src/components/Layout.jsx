import { NavLink, Outlet, Link } from "react-router-dom";
import { BadgeCheck, FileText, LayoutDashboard, Package, Users } from "lucide-react";
import { Seal } from "./ui";

const LINKS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/templates", label: "Templates", icon: FileText },
  { to: "/import", label: "Import participants", icon: Users },
  { to: "/batches", label: "Batches", icon: Package },
  { to: "/verify", label: "Verify certificate", icon: BadgeCheck },
];

export default function Layout() {
  return (
    <div className="shell">
      <aside className="sidebar">
        <Link to="/" className="brand" style={{ textDecoration: "none", color: "inherit" }}>
          <Seal size={34} />
          <span className="brand-text">
            <span className="brand-name">CertGen</span>
            <span className="brand-sub">Certificate studio</span>
          </span>
        </Link>
        <nav className="nav">
          {LINKS.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? "active" : "")}>
              <Icon />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">CertGen · Certificate studio</div>
      </aside>
      <main className="main">
        <div className="container">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
