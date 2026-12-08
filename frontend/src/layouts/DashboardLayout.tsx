import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BookOpen,
  CopyCheck,
  Database,
  FileText,
  FlaskConical,
  GitBranch,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Redo2,
  Scale,
  ShieldCheck,
  Sliders,
  Sparkles,
  Sun,
  Trash2,
  Undo2,
  Upload,
  X,
} from "lucide-react";
import { Badge, Button } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { cn } from "@/utils/cn";

export const NAV_ITEMS = [
  { label: "Overview", path: "/app/overview", icon: LayoutDashboard },
  { label: "Upload Dataset", path: "/app/upload", icon: Upload },
  { label: "Dataset Profiling", path: "/app/profiling", icon: BarChart3 },
  { label: "Data Quality", path: "/app/quality", icon: ShieldCheck },
  { label: "Missing Values", path: "/app/missing", icon: Sparkles },
  { label: "Duplicate Records", path: "/app/duplicates", icon: CopyCheck },
  { label: "Outlier Detection", path: "/app/outliers", icon: Activity },
  { label: "Feature Analysis", path: "/app/features", icon: GitBranch },
  { label: "Data Preprocessing", path: "/app/preprocessing", icon: Sliders },
  { label: "Class Imbalance", path: "/app/imbalance", icon: Scale },
  { label: "ML Playground", path: "/app/ml", icon: FlaskConical },
  { label: "Transformation History", path: "/app/history", icon: History },
  { label: "Reports and Export", path: "/app/reports", icon: FileText },
  { label: "Learning Hub", path: "/app/learning", icon: BookOpen },
];

export function DashboardLayout() {
  const {
    theme,
    toggleTheme,
    session,
    clearSession,
    undo,
    redo,
    sidebarCollapsed,
    setSidebarCollapsed,
  } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();

  const SidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center justify-between border-b border-border px-3">
        <button
          onClick={() => navigate("/")}
          className="flex items-center gap-2.5 text-left focus:outline-none"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground font-bold">
            <Activity className="h-4 w-4" />
          </div>
          {!sidebarCollapsed && (
            <div>
              <div className="text-sm font-bold tracking-tight">DataDoctor</div>
              <div className="text-[10px] text-muted-foreground">Diagnose. Clean. Learn.</div>
            </div>
          )}
        </button>
        <button
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
          className="hidden lg:inline-flex rounded-md p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
          title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-label="Toggle sidebar"
        >
          {sidebarCollapsed ? (
            <PanelLeftOpen className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
        </button>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden rounded-md p-1.5 text-muted-foreground hover:bg-muted"
          aria-label="Close navigation menu"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto p-2 space-y-0.5" aria-label="Primary Navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              onClick={() => setMobileOpen(false)}
              title={sidebarCollapsed ? item.label : undefined}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground",
                  sidebarCollapsed && "justify-center px-2"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
            </NavLink>
          );
        })}
      </nav>

      {!sidebarCollapsed && (
        <div className="border-t border-border p-3 text-[11px] text-muted-foreground">
          <div className="font-medium text-foreground">Local Statistical Engine</div>
          <div className="mt-0.5">No external LLM • Session isolated</div>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden lg:flex flex-col border-r border-border bg-card transition-all duration-200 shrink-0 sticky top-0 h-screen",
          sidebarCollapsed ? "w-16" : "w-60"
        )}
      >
        {SidebarContent}
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-64 bg-card border-r border-border h-full">
            {SidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-card/95 px-4 backdrop-blur">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-md p-1.5 text-muted-foreground hover:bg-muted"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            {session ? (
              <div className="flex flex-wrap items-center gap-2 min-w-0">
                <Badge variant="default" className="gap-1.5 max-w-[200px] truncate">
                  <Database className="h-3 w-3 shrink-0" />
                  <span className="truncate">{session.filename}</span>
                </Badge>
                <span className="hidden sm:inline text-xs text-muted-foreground font-mono">
                  {session.rows.toLocaleString()} × {session.columns}
                </span>
                <Badge variant="outline" className="hidden md:inline-flex font-mono text-[10px]">
                  v{session.current_version} • ID:{session.session_id.slice(0, 8)}
                </Badge>
              </div>
            ) : (
              <span className="text-xs text-muted-foreground">No dataset loaded</span>
            )}
          </div>

          <div className="flex items-center gap-1.5">
            {session && (
              <>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={undo}
                  disabled={!session.can_undo}
                  title="Undo last transformation"
                  className="h-8 px-2.5"
                >
                  <Undo2 className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Undo</span>
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={redo}
                  disabled={!session.can_redo}
                  title="Redo transformation"
                  className="h-8 px-2.5"
                >
                  <Redo2 className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Redo</span>
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={clearSession}
                  title="Delete current dataset session"
                  className="h-8 px-2 text-muted-foreground hover:text-destructive"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </>
            )}
            <Button
              size="icon"
              variant="outline"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="h-8 w-8"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
