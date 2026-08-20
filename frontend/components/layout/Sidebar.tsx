"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, MapPin, Activity, AlertTriangle, Sprout,
  Map, BarChart3, FileText, Bell, Brain, ShieldCheck,
  Settings, Users, Database, ChevronRight,
} from "lucide-react";
import { clsx } from "clsx";
import { useUnreadAlertCount } from "@/services/analyticsService";
import { useCurrentUser } from "@/services/authService";

const NAV_ITEMS = [
  { label: "Overview",        href: "/",                icon: LayoutDashboard },
  { label: "Fields",          href: "/fields",          icon: MapPin },
  { label: "Crop Health",     href: "/health",          icon: Activity },
  { label: "Stress Monitor",  href: "/stress",          icon: AlertTriangle },
  { label: "Recommendations", href: "/recommendations", icon: Sprout },
  { label: "Maps",            href: "/maps",            icon: Map },
  { label: "Analytics",       href: "/analytics",       icon: BarChart3 },
  { label: "Reports",         href: "/reports",         icon: FileText },
  { label: "Alerts",          href: "/alerts",          icon: Bell, showBadge: true },
  { label: "Models",          href: "/models",          icon: Brain },
  { label: "Data Quality",    href: "/data-quality",    icon: ShieldCheck },
];

const ADMIN_ITEMS = [
  { label: "Users",        href: "/admin/users",    icon: Users },
  { label: "Data Sources", href: "/admin/sources",  icon: Database },
  { label: "Settings",     href: "/admin/settings", icon: Settings },
];

function NavItem({
  href,
  icon: Icon,
  label,
  badge,
}: {
  href: string;
  icon: React.ElementType;
  label: string;
  badge?: number;
}) {
  const pathname = usePathname();
  const isActive = pathname === href || (href !== "/" && pathname.startsWith(href));

  return (
    <Link
      href={href}
      className={clsx(
        "flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors group",
        isActive
          ? "bg-brand-700/30 text-brand-300 border border-brand-700/40"
          : "text-slate-400 hover:text-slate-200 hover:bg-surface-card"
      )}
    >
      <Icon
        size={16}
        className={clsx(
          isActive ? "text-brand-400" : "text-slate-500 group-hover:text-slate-300"
        )}
      />
      <span className="flex-1">{label}</span>

      {/* Unread badge */}
      {badge !== undefined && badge > 0 && (
        <span className="flex-shrink-0 min-w-[18px] h-[18px] flex items-center justify-center rounded-full bg-red-500 text-white text-[10px] font-bold px-1 leading-none">
          {badge > 99 ? "99+" : badge}
        </span>
      )}

      {isActive && !badge && (
        <ChevronRight size={12} className="ml-auto text-brand-500" />
      )}
    </Link>
  );
}

export function Sidebar() {
  const { data: unreadCount = 0 } = useUnreadAlertCount();
  const { data: currentUser } = useCurrentUser();

  return (
    <aside className="w-56 flex-shrink-0 bg-surface-card border-r border-surface-border flex flex-col">
      {/* Logo */}
      <div className="h-14 flex items-center px-4 border-b border-surface-border">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-brand-600 flex items-center justify-center">
            <Sprout size={14} className="text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold text-slate-100 leading-none">CropHealth</div>
            <div className="text-[10px] text-slate-500 mt-0.5 leading-none">AgriIntelligence</div>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto p-2 space-y-0.5">
        {NAV_ITEMS.map(item => (
          <NavItem
            key={item.href}
            href={item.href}
            icon={item.icon}
            label={item.label}
            badge={item.showBadge ? (unreadCount > 0 ? unreadCount : undefined) : undefined}
          />
        ))}

        {currentUser?.role === "ADMIN" && (
          <>
            <div className="pt-4 pb-1 px-3">
              <span className="text-[10px] text-slate-600 uppercase tracking-widest font-medium">
                Admin
              </span>
            </div>
            {ADMIN_ITEMS.map(item => (
              <NavItem key={item.href} href={item.href} icon={item.icon} label={item.label} />
            ))}
          </>
        )}
      </nav>

      {/* Bottom info */}
      <div className="p-3 border-t border-surface-border">
        <div className="text-[10px] text-slate-600 text-center">
          Crop Health Platform v1.0
        </div>
      </div>
    </aside>
  );
}
