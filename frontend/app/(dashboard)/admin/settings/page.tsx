"use client";

import { useSystemConfig } from "@/services/systemService";
import { Info } from "lucide-react";

function ConfigGroup({ title, entries }: { title: string; entries: [string, string | number | boolean][] }) {
  return (
    <div className="card">
      <h2 className="section-heading mb-3">{title}</h2>
      <div className="space-y-2">
        {entries.map(([key, value]) => (
          <div key={key} className="flex items-center justify-between text-sm py-1.5 border-b border-surface-border last:border-0">
            <span className="text-slate-400">{key.replace(/_/g, " ")}</span>
            <span className="text-slate-200 font-medium">{String(value)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function SettingsPage() {
  const { data, isLoading } = useSystemConfig();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Settings</h1>
        <p className="text-slate-400 text-sm mt-1">
          Current operational configuration.
        </p>
      </div>

      <div className="flex items-start gap-2 text-xs text-slate-400 bg-surface-card border border-surface-border rounded-lg p-3">
        <Info size={14} className="flex-shrink-0 mt-0.5 text-brand-400" />
        <span>
          {data?.note ??
            "Configured via environment variables. Changing a value requires editing .env and restarting the backend."}
        </span>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array(6).fill(0).map((_, i) => (
            <div key={i} className="card h-32 animate-pulse" />
          ))}
        </div>
      ) : data ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <ConfigGroup title="Application" entries={Object.entries(data.app)} />
          <ConfigGroup title="Satellite" entries={Object.entries(data.satellite)} />
          <ConfigGroup title="Weather" entries={Object.entries(data.weather)} />
          <ConfigGroup title="Anomaly Thresholds" entries={Object.entries(data.anomaly_thresholds)} />
          <ConfigGroup title="Health Score Bands" entries={Object.entries(data.health_score_bands)} />
          <ConfigGroup title="Alerting" entries={Object.entries(data.alerting)} />
          <ConfigGroup title="Recommendations" entries={Object.entries(data.recommendations)} />
        </div>
      ) : (
        <div className="card text-slate-500 text-sm py-8 text-center">
          Failed to load configuration.
        </div>
      )}
    </div>
  );
}
