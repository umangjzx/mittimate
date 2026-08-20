"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/services/api";
import {
  Activity, AlertTriangle, CheckCircle, XCircle, BarChart2, Droplets,
} from "lucide-react";
import { clsx } from "clsx";

interface OverviewMetrics {
  total_fields: number;
  healthy: number;
  mild_stress: number;
  at_risk: number;
  critical: number;
  avg_health_score?: number;
  water_stress_pct?: number;
  no_data: number;
}

interface MetricTileProps {
  label: string;
  value: string | number;
  icon: React.ElementType;
  color: string;
  sub?: string;
  loading?: boolean;
}

function MetricTile({ label, value, icon: Icon, color, sub, loading }: MetricTileProps) {
  return (
    <div className="metric-tile">
      <div className="flex items-center justify-between mb-3">
        <span className="metric-label">{label}</span>
        <div
          className="w-8 h-8 rounded-lg flex items-center justify-center"
          style={{ backgroundColor: `${color}20` }}
        >
          <Icon size={15} style={{ color }} />
        </div>
      </div>
      {loading ? (
        <div className="h-8 w-16 bg-surface rounded animate-pulse" />
      ) : (
        <div className="metric-value" style={{ color }}>
          {value}
        </div>
      )}
      {sub && !loading && (
        <div className="text-xs text-slate-500 mt-1">{sub}</div>
      )}
    </div>
  );
}

export function OverviewMetrics() {
  const { data, isLoading } = useQuery({
    queryKey: ["system-overview"],
    queryFn: async () => {
      const res = await apiClient.get<OverviewMetrics>("/system/overview");
      return res.data;
    },
    staleTime: 60_000,
    retry: 1,
  });

  const total = data?.total_fields ?? 0;
  const avgScore = data?.avg_health_score;

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
      <MetricTile
        label="Total Fields"
        value={total || "—"}
        icon={BarChart2}
        color="#94a3b8"
        loading={isLoading}
      />
      <MetricTile
        label="Healthy"
        value={data?.healthy ?? "—"}
        icon={CheckCircle}
        color="#22c55e"
        sub={total > 0 && data?.healthy !== undefined
          ? `${Math.round((data.healthy / total) * 100)}%`
          : undefined}
        loading={isLoading}
      />
      <MetricTile
        label="Mild Stress"
        value={data?.mild_stress ?? "—"}
        icon={AlertTriangle}
        color="#facc15"
        sub={total > 0 && data?.mild_stress !== undefined
          ? `${Math.round((data.mild_stress / total) * 100)}%`
          : undefined}
        loading={isLoading}
      />
      <MetricTile
        label="At Risk"
        value={data?.at_risk ?? "—"}
        icon={AlertTriangle}
        color="#f97316"
        sub={total > 0 && data?.at_risk !== undefined
          ? `${Math.round((data.at_risk / total) * 100)}%`
          : undefined}
        loading={isLoading}
      />
      <MetricTile
        label="Critical"
        value={data?.critical ?? "—"}
        icon={XCircle}
        color="#ef4444"
        loading={isLoading}
      />
      <MetricTile
        label="Avg Health"
        value={avgScore !== undefined ? `${Math.round(avgScore)}` : "—"}
        icon={Activity}
        color="#3b82f6"
        sub={avgScore !== undefined ? "/100" : "Run analysis"}
        loading={isLoading}
      />
    </div>
  );
}
