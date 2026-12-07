import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart2,
  Bell,
  BookOpen,
  BookText,
  Calendar,
  FileText,
  Home,
  LogOut,
  Menu,
  Moon,
  MoreHorizontal,
  PlusCircle,
  Settings,
  Smile,
  Sparkles,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import NotificationBell from "./NotificationBell";

const SIDEBAR_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: Home, ready: true },
  { to: "/calendar", label: "Calendar", icon: Calendar, ready: true },
  { to: "/periods", label: "Period Log", icon: PlusCircle, ready: true },
  { to: "/symptoms", label: "Symptoms", icon: Activity, ready: true },
  { to: "/mood", label: "Mood", icon: Smile, ready: true },
  { to: "/journal", label: "Journal", icon: BookText, ready: true },
  { to: "/insights", label: "Insights", icon: BarChart2, ready: true },
  { to: "/reminders", label: "Reminders", icon: Bell, ready: true },
  { to: "/learn", label: "Learn", icon: BookOpen, ready: true },
  { to: "/profile", label: "Profile", icon: User, ready: true },
  { to: "/settings", label: "Privacy & Settings", icon: Settings, ready: true },
  { to: "/luna", label: "Luna AI", icon: Sparkles, ready: true },
];

const MOBILE_TABS = [
  { to: "/dashboard", label: "Home", icon: Home },
  { to: "/calendar", label: "Calendar", icon: Calendar },
  { to: "/periods", label: "Log", icon: PlusCircle },
  { to: "/luna", label: "Luna", icon: Sparkles },
  { to: "/settings", label: "More", icon: MoreHorizontal },
];

export default function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  const navItemClass = ({ isActive }) =>
    `flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors duration-150 ${
      isActive
        ? "bg-lavender-light text-primary"
        : "text-muted hover:bg-lavender-light/60 hover:text-ink"
    }`;

  return (
    <div className="flex min-h-screen bg-cream text-ink">
      {/* Desktop / Tablet Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-lavender-light bg-surface transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-lavender-light px-5 py-4">
          <Link to="/dashboard" className="inline-flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-lavender-light text-primary">
              <Moon className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="font-[family-name:var(--font-display)] text-lg font-semibold text-ink">
              HerCycle AI
            </span>
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
            className="rounded-lg p-1.5 text-muted hover:bg-lavender-light lg:hidden cursor-pointer"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Workspace navigation" className="flex-1 space-y-1 p-3">
          {SIDEBAR_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={navItemClass}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </span>
                {!item.ready && (
                  <span className="rounded-full bg-cream px-2 py-0.5 text-[11px] font-normal text-muted">
                    Soon
                  </span>
                )}
              </NavLink>
            );
          })}
          {user?.role === "admin" && (
            <NavLink
              to="/admin/knowledge"
              onClick={() => setSidebarOpen(false)}
              className={navItemClass}
            >
              <span className="flex items-center gap-2.5">
                <FileText className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Admin Knowledge</span>
              </span>
            </NavLink>
          )}
        </nav>

        <div className="border-t border-lavender-light p-4 space-y-3">
          <div className="text-xs">
            <p className="font-medium text-ink truncate">{user?.name}</p>
            <p className="text-muted truncate">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-lavender/60 px-3 py-2 text-sm font-medium text-ink hover:bg-lavender-light transition-colors cursor-pointer"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Tablet backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-ink/30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Main content area */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-lavender-light bg-cream/95 px-4 py-3 backdrop-blur-sm lg:hidden">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open menu"
            className="hidden sm:inline-flex rounded-xl p-2 text-ink hover:bg-lavender-light cursor-pointer"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>
          <span className="font-[family-name:var(--font-display)] text-base font-semibold text-ink">
            HerCycle AI
          </span>
          <div className="flex items-center gap-1">
            <NotificationBell />
            <Link
              to="/profile"
              className="rounded-xl p-2 text-muted hover:bg-lavender-light hover:text-ink"
              aria-label="Profile"
            >
              <User className="h-5 w-5" aria-hidden="true" />
            </Link>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 pb-24 sm:px-6 md:pb-8 lg:px-8">
          <Outlet />
        </main>
      </div>

      {/* Mobile 5-item bottom navigation */}
      <nav
        aria-label="Mobile navigation"
        className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-around border-t border-lavender-light bg-surface py-2 md:hidden"
      >
        {MOBILE_TABS.map((tab) => {
          const Icon = tab.icon;
          return (
            <NavLink
              key={tab.to}
              to={tab.to}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-2 py-1 text-[11px] font-medium ${
                  isActive ? "text-primary" : "text-muted"
                }`
              }
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span>{tab.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
