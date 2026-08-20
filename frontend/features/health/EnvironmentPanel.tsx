"use client";

import { useFieldHealth } from "@/services/fieldService";
import { CloudRain, Thermometer, Layers, Satellite, Database } from "lucide-react";

function Row({ icon: Icon, label, value }: { icon: React.ElementType; label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between py-1.5 text-sm">
      <span className="flex items-center gap-2 text-slate-400">
        <Icon size={13} className="text-slate-500" />
        {label}
      </span>
      <span className="text-slate-200 font-medium">{value}</span>
    </div>
  );
}

export function EnvironmentPanel({ fieldId }: { fieldId: string }) {
  const { data: health, isLoading } = useFieldHealth(fieldId);

  if (isLoading) return <div className="h-40 bg-surface rounded animate-pulse" />;
  if (!health) return <div className="text-sm text-slate-500 py-2">No environmental data yet.</div>;

  return (
    <div className="divide-y divide-surface-border/60">
      <Row icon={CloudRain} label="Rainfall (recent)" value={health.latest_rainfall_mm != null ? `${health.latest_rainfall_mm} mm` : "—"} />
      <Row
        icon={CloudRain}
        label="Rainfall anomaly"
        value={
          health.rainfall_anomaly_pct != null
            ? <span className={health.rainfall_anomaly_pct < -15 ? "text-orange-400" : ""}>{health.rainfall_anomaly_pct > 0 ? "+" : ""}{health.rainfall_anomaly_pct}%</span>
            : "—"
        }
      />
      <Row icon={Thermometer} label="Temperature" value={health.latest_temperature_c != null ? `${health.latest_temperature_c}°C` : "—"} />
      <Row icon={Layers} label="Soil type" value={health.soil_type ?? "Not recorded"} />
      <Row icon={Satellite} label="Data source" value={health.latest_source ?? "—"} />
      <Row icon={Database} label="Cloud cover" value={health.latest_cloud_percentage != null ? `${health.latest_cloud_percentage}%` : "—"} />
      {health.gee_image_id && (
        <div className="pt-2 text-[10px] text-slate-600 break-all">
          Source image: {health.gee_image_id}
        </div>
      )}
    </div>
  );
}
