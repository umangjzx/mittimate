"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/services/api";
import { useCurrentUser } from "@/services/authService";
import { formatDistanceToNow } from "date-fns";
import { Bell, CheckCircle, AlertTriangle, XCircle, Info, Eye } from "lucide-react";
import { clsx } from "clsx";

// ---- Types ----
interface Alert {
  id: string;
  field_id: string;
  field_name?: string;
  alert_type: string;
  severity: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

interface AlertsResponse {
  items: Alert[];
  total: number;
  unread: number;
}

// ---- Severity config ----
const SEVERITY_CONFIG: Record<string, { label: string; icon: React.ElementType; className: string }> = {
  CRITICAL:  { label: "Critical",  icon: XCircle,       className: "stress-severe"   },
  HIGH:      { label: "High",      icon: AlertTriangle, className: "stress-moderate" },
  MEDIUM:    { label: "Medium",    icon: AlertTriangle, className: "stress-mild"     },
  LOW:       { label: "Low",       icon: Info,          className: "stress-healthy"  },
};

const ALERT_TYPE_LABELS: Record<string, string> = {
  STRESS_DETECTED:           "Stress Detected",
  HEALTH_DECLINE:            "Health Decline",
  NDVI_CONSECUTIVE_DECLINE:  "NDVI Consecutive Decline",
  DATA_QUALITY_WARNING:      "Data Quality Warning",
  PIPELINE_ERROR:            "Pipeline Error",
};

// ---- Hooks ----
function useAlerts(unreadOnly: boolean) {
  return useQuery({
    queryKey: ["alerts", unreadOnly],
    queryFn: async () => {
      const res = await apiClient.get<AlertsResponse>("/alerts", {
        params: unreadOnly ? { unread: true } : {},
      });
      return res.data;
    },
    refetchInterval: 30_000,
  });
}

function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (alertId: string) => {
      await apiClient.patch(`/alerts/${alertId}/read`);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["alerts"] });
      qc.invalidateQueries({ queryKey: ["alerts-unread-count"] });
    },
  });
}

function useMarkAllRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await apiClient.post("/alerts/mark-all-read");
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["alerts"] });
      qc.invalidateQueries({ queryKey: ["alerts-unread-count"] });
    },
  });
}

// ---- Components ----
function AlertRow({ alert, canMarkRead }: { alert: Alert; canMarkRead: boolean }) {
  const markRead = useMarkRead();
  const sev = SEVERITY_CONFIG[alert.severity] ?? SEVERITY_CONFIG.MEDIUM;
  const SevIcon = sev.icon;

  return (
    <div
      className={clsx(
        "flex items-start gap-3 p-3 rounded-lg border transition-colors",
        alert.is_read
          ? "bg-surface border-surface-border opacity-60"
          : "bg-surface-card border-surface-border hover:border-slate-600"
      )}
    >
      {/* Unread indicator */}
      {!alert.is_read && (
        <span className="w-1.5 h-1.5 rounded-full bg-brand-500 mt-2 flex-shrink-0" />
      )}

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className={clsx("stress-badge text-[10px]", sev.className)}>
            <SevIcon size={9} className="mr-1" />
            {sev.label}
          </span>
          <span className="text-xs text-slate-400 font-medium">
            {ALERT_TYPE_LABELS[alert.alert_type] ?? alert.alert_type}
          </span>
          {alert.field_name && (
            <a
              href={`/fields/${alert.field_id}`}
              className="text-xs text-brand-400 hover:text-brand-300 underline underline-offset-2 truncate"
            >
              {alert.field_name}
            </a>
          )}
        </div>
        <p className="text-sm text-slate-200 mt-1 leading-snug">{alert.message}</p>
        <p className="text-[11px] text-slate-500 mt-1">
          {formatDistanceToNow(new Date(alert.created_at), { addSuffix: true })}
        </p>
      </div>

      {!alert.is_read && canMarkRead && (
        <button
          onClick={() => markRead.mutate(alert.id)}
          disabled={markRead.isPending}
          className="flex-shrink-0 p-1.5 rounded-lg text-slate-500 hover:text-brand-400 hover:bg-surface transition-colors"
          title="Mark as read"
          aria-label="Mark alert as read"
        >
          <Eye size={14} />
        </button>
      )}
    </div>
  );
}

// ---- Page ----
export default function AlertsPage() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, isLoading, isError } = useAlerts(unreadOnly);
  const markAllRead = useMarkAllRead();
  const { data: currentUser } = useCurrentUser();
  const canMarkRead = !!currentUser && currentUser.role !== "VIEWER";

  const alerts = data?.items ?? [];
  const unreadCount = data?.unread ?? 0;

  return (
    <div className="space-y-5 max-w-3xl">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100 flex items-center gap-2">
            Alerts
            {unreadCount > 0 && (
              <span className="text-sm bg-red-900/40 text-red-300 border border-red-700/50 px-2 py-0.5 rounded-full font-medium">
                {unreadCount} unread
              </span>
            )}
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Field-level stress and health alerts.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setUnreadOnly((v: boolean) => !v)}
            className={clsx(
              "text-xs px-3 py-1.5 rounded-lg border transition-colors",
              unreadOnly
                ? "bg-brand-700/30 text-brand-300 border-brand-700/50"
                : "text-slate-400 border-surface-border hover:border-slate-500"
            )}
          >
            {unreadOnly ? "Showing unread" : "Show unread only"}
          </button>
          {unreadCount > 0 && canMarkRead && (
            <button
              onClick={() => markAllRead.mutate()}
              disabled={markAllRead.isPending}
              className="btn-secondary text-xs py-1.5"
            >
              <CheckCircle size={12} className="mr-1.5" />
              Mark all read
            </button>
          )}
        </div>
      </div>

      {/* Alert triggers info card */}
      {alerts.length === 0 && !isLoading && (
        <div className="card space-y-3">
          <div className="flex items-center gap-2 text-slate-300">
            <Bell size={15} className="text-brand-400" />
            <span className="font-medium text-sm">
              {unreadOnly ? "No unread alerts." : "No alerts yet."}
            </span>
          </div>
          <p className="text-slate-500 text-sm">
            Alerts are automatically triggered when:
          </p>
          <ul className="space-y-1.5 text-sm text-slate-400">
            {[
              "Stress class reaches MODERATE or SEVERE",
              "Field health score drops 15+ points between observations",
              "NDVI declines for 3 or more consecutive observations",
            ].map(item => (
              <li key={item} className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-brand-500 flex-shrink-0" />
                {item}
              </li>
            ))}
          </ul>
          <p className="text-xs text-slate-600">
            Run a field analysis to start generating alerts.
          </p>
        </div>
      )}

      {/* Loading */}
      {isLoading && (
        <div className="space-y-2">
          {[1, 2, 3].map(i => (
            <div key={i} className="card h-16 animate-pulse" />
          ))}
        </div>
      )}

      {/* Error — API not yet available */}
      {isError && (
        <div className="card text-slate-500 text-sm">
          Alert API not yet available. Ensure the backend is running and
          the <code className="bg-surface px-1 rounded">/alerts</code> endpoint
          is registered (Phase 6).
        </div>
      )}

      {/* Alert list */}
      {!isLoading && alerts.length > 0 && (
        <div className="space-y-2">
          {alerts.map(alert => (
            <AlertRow key={alert.id} alert={alert} canMarkRead={canMarkRead} />
          ))}
          <div className="text-xs text-slate-500 text-right pt-1">
            {data?.total} total alerts
          </div>
        </div>
      )}
    </div>
  );
}
