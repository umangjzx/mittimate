"use client";

import { useEffect, useRef, useState } from "react";
import { Bell, Search, User, FlaskConical, LogOut } from "lucide-react";
import { useSystemHealth } from "@/services/systemService";
import { useUnreadAlertCount } from "@/services/analyticsService";
import { useCurrentUser } from "@/services/authService";

export function TopBar() {
  const { data: health } = useSystemHealth();
  const { data: unreadCount = 0 } = useUnreadAlertCount();
  const { data: currentUser } = useCurrentUser();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const onClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, [menuOpen]);

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    window.location.href = "/login";
  };

  return (
    <header className="h-14 bg-surface-card border-b border-surface-border flex items-center px-6 gap-4 flex-shrink-0">
      {/* Search */}
      <div className="flex-1 max-w-md">
        <div className="relative">
          <Search
            size={14}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
          />
          <input
            type="text"
            placeholder="Search fields, districts, farmers..."
            className="input pl-9 py-1.5 text-sm h-8"
          />
        </div>
      </div>

      <div className="flex items-center gap-2 ml-auto">
        {/* Demo mode pill */}
        {health?.demo_mode && (
          <div className="flex items-center gap-1.5 bg-yellow-900/30 border border-yellow-700/50 text-yellow-300 text-xs font-medium px-2.5 py-1 rounded-full">
            <FlaskConical size={11} />
            Demo Mode
          </div>
        )}

        {/* Alerts */}
        <button
          className="relative p-2 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-surface transition-colors"
          aria-label="Notifications"
        >
          <Bell size={16} />
          {unreadCount > 0 && (
            <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 bg-red-500 rounded-full" />
          )}
        </button>

        {/* User avatar */}
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen((v) => !v)}
            className="flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-surface transition-colors"
            aria-haspopup="menu"
            aria-expanded={menuOpen}
          >
            <div className="w-7 h-7 rounded-full bg-brand-700 flex items-center justify-center">
              <User size={14} className="text-brand-200" />
            </div>
            <span className="text-sm text-slate-300 hidden sm:block">
              {currentUser?.name ?? "..."}
            </span>
          </button>

          {menuOpen && (
            <div
              role="menu"
              className="absolute right-0 top-full mt-2 w-52 bg-surface-card border border-surface-border rounded-lg shadow-card py-1 z-50"
            >
              <div className="px-3 py-2 border-b border-surface-border">
                <div className="text-sm font-medium text-slate-200 truncate">
                  {currentUser?.name ?? "..."}
                </div>
                <div className="text-xs text-slate-500 truncate">
                  {currentUser?.email ?? ""}
                </div>
              </div>
              <button
                role="menuitem"
                onClick={handleLogout}
                className="w-full flex items-center gap-2 px-3 py-2 text-sm text-slate-300 hover:bg-surface hover:text-red-400 transition-colors"
              >
                <LogOut size={14} />
                Log out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
