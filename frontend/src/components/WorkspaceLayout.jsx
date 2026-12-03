import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  ClipboardCheck,
  Eye,
  FileVideo,
  Home,
  LayoutDashboard,
  Menu,
  UserRound,
  X,
} from "lucide-react";

const NAVIGATION = [
  { label: "Dashboard", icon: LayoutDashboard, path: "/" },
  { label: "Video Analysis", icon: FileVideo, path: "/upload" },
  { label: "Pose Visualization", icon: Eye, path: "/pose-visualization" },
  { label: "Data Analytics", icon: BarChart3, path: "/analytics" },
  { label: "Judge Review & History", icon: ClipboardCheck, path: "/reviews" },
  { label: "Dataset & Research Insights", icon: BookOpen, path: "/research" },
];

function WorkspaceLayout({ title, breadcrumb, badgeText = "System Ready", children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const isActive = (path) => {
    if (path === "/") return location.pathname === "/";
    if (path === "/reviews") {
      return location.pathname.startsWith("/reviews") || location.pathname.startsWith("/history");
    }
    if (path === "/upload") {
      return location.pathname.startsWith("/upload") || location.pathname.startsWith("/analysis");
    }
    return location.pathname.startsWith(path);
  };

  return (
    <div className="min-h-screen bg-[#FAF7F3] text-[#422522] md:flex">
      {/* SIDEBAR */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-[250px] shrink-0
        flex-col bg-[#572A2B] px-4 py-5 text-white
        transition-transform duration-300 md:sticky md:top-0
        md:h-screen md:translate-x-0
        ${mobileOpen ? "translate-x-0" : "-translate-x-full"}`}
      >
        <div className="mb-8 flex items-center gap-3 px-1">
          <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[#F47B42] text-2xl font-extrabold text-white">
            M
          </div>

          <div className="min-w-0">
            <h1 className="text-base font-extrabold tracking-tight">
              Mallakhamb <span className="text-orange-300">AI</span>
            </h1>
            <p className="mt-0.5 text-[9px] tracking-wider text-orange-100/70">
              PERFORMANCE ANALYSIS
            </p>
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="ml-auto rounded-lg p-1 text-white/70 md:hidden"
            aria-label="Close sidebar"
          >
            <X size={19} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          <p className="mb-3 px-3 text-[10px] font-bold tracking-[2px] text-orange-100/50">
            WORKSPACE
          </p>
          <nav className="space-y-1.5">
            {NAVIGATION.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.path);
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13px] font-medium transition ${
                    active
                      ? "bg-[#C85B2B] text-white shadow-md"
                      : "text-white/75 hover:bg-white/10 hover:text-white"
                  }`}
                >
                  <Icon size={17} className="shrink-0" />
                  <span className="truncate">{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="mt-6 border-t border-white/15 pt-4">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-white/15">
              <UserRound size={19} />
            </div>
            <div>
              <p className="text-sm font-bold">Judge &amp; Researcher</p>
              <p className="text-[11px] text-white/60">Decision-Support Mode</p>
            </div>
          </div>
        </div>
      </aside>

      {mobileOpen && (
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation overlay"
          className="fixed inset-0 z-40 bg-black/40 md:hidden"
        />
      )}

      <main className="min-w-0 flex-1">
        <div className="mx-auto w-full max-w-[1550px] px-5 py-5 sm:px-7 lg:px-9">
          <header className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-[#EDE3DC] pb-4">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg p-2 text-[#704342] hover:bg-white md:hidden"
                aria-label="Open navigation"
              >
                <Menu size={21} />
              </button>
              <div>
                <p className="flex items-center gap-2 text-[11px] text-[#927B76]">
                  <Home size={12} />
                  {breadcrumb || `Workspace / ${title}`}
                </p>
                <h2 className="mt-0.5 text-xl font-extrabold text-[#542C2B]">
                  {title}
                </h2>
              </div>
            </div>

            <div className="flex items-center gap-2 rounded-full border border-green-100 bg-green-50 px-3 py-2 text-[11px] font-semibold text-green-700">
              <span className="h-2 w-2 rounded-full bg-green-500" />
              {badgeText}
            </div>
          </header>

          {children}

          <footer className="mt-8 flex flex-col items-center gap-2 border-t border-[#EDE3DC] py-4 text-center sm:flex-row sm:justify-center">
            <div className="hidden h-px flex-1 bg-[#E7C9B8] sm:block" />
            <p className="text-[10px] text-[#927B76]">
              AI-Assisted Mallakhamb Performance Analysis &amp; Judge Decision-Support System
            </p>
            <div className="hidden h-px flex-1 bg-[#E7C9B8] sm:block" />
          </footer>
        </div>
      </main>
    </div>
  );
}

export default WorkspaceLayout;
