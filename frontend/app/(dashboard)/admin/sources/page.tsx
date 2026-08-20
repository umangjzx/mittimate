"use client";

import { useSystemHealth, usePipelineHealth } from "@/services/systemService";
import { Satellite, Database, Cloud, CheckCircle, XCircle, FlaskConical } from "lucide-react";
import { clsx } from "clsx";

function StatusPill({ status }: { status: "ok" | "warn" | "error" }) {
  const config = {
    ok: { label: "Connected", className: "bg-green-900/30 text-green-300 border-green-700/50", Icon: CheckCircle },
    warn: { label: "Demo Mode", className: "bg-yellow-900/30 text-yellow-300 border-yellow-700/50", Icon: FlaskConical },
    error: { label: "Unavailable", className: "bg-red-900/30 text-red-300 border-red-700/50", Icon: XCircle },
  }[status];
  const { Icon } = config;
  return (
    <span className={clsx("flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border font-medium", config.className)}>
      <Icon size={12} />
      {config.label}
    </span>
  );
}

function StatTile({ label, value, color }: { label: string; value: string | number; color?: string }) {
  return (
    <div className="metric-tile">
      <div className="metric-label mb-2">{label}</div>
      <div className="metric-value" style={color ? { color } : undefined}>
        {value}
      </div>
    </div>
  );
}

export default function DataSourcesPage() {
  const { data: health, isLoading: healthLoading } = useSystemHealth();
  const { data: pipeline, isLoading: pipelineLoading } = usePipelineHealth();

  const geeStatus: "ok" | "warn" | "error" =
    pipeline?.gee_status === "available" ? "ok" : pipeline?.gee_status === "demo_mode" ? "warn" : "error";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Data Sources</h1>
        <p className="text-slate-400 text-sm mt-1">
          Live status of the satellite pipeline and core infrastructure.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="card flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Satellite size={18} className="text-brand-500" />
            <div>
              <div className="text-sm font-medium text-slate-200">Google Earth Engine</div>
              <div className="text-xs text-slate-500 mt-0.5">Satellite imagery source</div>
            </div>
          </div>
          {pipelineLoading ? (
            <div className="h-6 w-20 bg-surface rounded-full animate-pulse" />
          ) : (
            <StatusPill status={geeStatus} />
          )}
        </div>

        <div className="card flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Database size={18} className="text-brand-500" />
            <div>
              <div className="text-sm font-medium text-slate-200">Database</div>
              <div className="text-xs text-slate-500 mt-0.5">PostgreSQL / PostGIS</div>
            </div>
          </div>
          {healthLoading ? (
            <div className="h-6 w-20 bg-surface rounded-full animate-pulse" />
          ) : (
            <StatusPill status={health?.services?.database === "ok" ? "ok" : "error"} />
          )}
        </div>

        <div className="card flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Cloud size={18} className="text-brand-500" />
            <div>
              <div className="text-sm font-medium text-slate-200">Redis / Celery</div>
              <div className="text-xs text-slate-500 mt-0.5">Job queue broker</div>
            </div>
          </div>
          {healthLoading ? (
            <div className="h-6 w-20 bg-surface rounded-full animate-pulse" />
          ) : (
            <StatusPill status={health?.services?.redis === "ok" ? "ok" : "error"} />
          )}
        </div>
      </div>

      <div className="card space-y-4">
        <h2 className="section-heading">Satellite Data Coverage</h2>
        {pipelineLoading ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {Array(4).fill(0).map((_, i) => (
              <div key={i} className="h-20 bg-surface rounded-lg animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatTile label="Total Fields" value={pipeline?.total_fields ?? "—"} />
            <StatTile
              label="With Observations"
              value={pipeline?.fields_with_observations ?? "—"}
              color="#22c55e"
            />
            <StatTile
              label="Without Observations"
              value={pipeline?.fields_without_observations ?? "—"}
              color={pipeline?.fields_without_observations ? "#f97316" : undefined}
            />
            <StatTile
              label={`Stale (>${pipeline?.stale_threshold_days ?? 10}d)`}
              value={pipeline?.stale_fields_count ?? "—"}
              color={pipeline?.stale_fields_count ? "#ef4444" : undefined}
            />
          </div>
        )}
      </div>
    </div>
  );
}
