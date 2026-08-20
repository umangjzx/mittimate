"use client";

import { useFieldTimeSeries } from "@/services/fieldService";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/services/api";
import { NDVIChart, type NDVIDataPoint } from "@/components/charts/NDVIChart";
import { useState } from "react";
import { clsx } from "clsx";
import { FlaskConical, TrendingDown, TrendingUp, Minus } from "lucide-react";

interface Props {
  fieldId: string;
}

const TIME_OPTIONS = [
  { label: "30d", days: 30 },
  { label: "60d", days: 60 },
  { label: "90d", days: 90 },
  { label: "180d", days: 180 },
];

function NDVITrend({ data }: { data: NDVIDataPoint[] }) {
  if (data.length < 2) return null;
  const first = data.find(d => d.ndvi != null)?.ndvi;
  const last = [...data].reverse().find(d => d.ndvi != null)?.ndvi;
  if (first == null || last == null) return null;
  const diff = last - first;
  const pct = Math.abs(Math.round((diff / first) * 100));
  const Icon = diff > 0.02 ? TrendingUp : diff < -0.02 ? TrendingDown : Minus;
  const color = diff > 0.02 ? "#22c55e" : diff < -0.02 ? "#ef4444" : "#94a3b8";
  return (
    <span className="flex items-center gap-1 text-xs font-medium" style={{ color }}>
      <Icon size={12} />
      {diff > 0 ? "+" : ""}{diff.toFixed(3)}
      <span className="text-slate-500">({pct}%)</span>
    </span>
  );
}

export function SatelliteTimeSeries({ fieldId }: Props) {
  const [days, setDays] = useState(90);
  const { data: tsData, isLoading: tsLoading } = useFieldTimeSeries(fieldId, days);

  // Fetch baseline for overlay
  const { data: baselineData } = useQuery({
    queryKey: ["field-baseline", fieldId],
    queryFn: async () => {
      const res = await apiClient.get(`/fields/${fieldId}/baseline`);
      return res.data;
    },
    enabled: !!fieldId,
    retry: false, // don't retry if endpoint not yet live
  });

  // Merge timeseries with baseline overlay values
  const chartData: NDVIDataPoint[] = (tsData?.observations ?? []).map((obs: any) => ({
    date: obs.date,
    ndvi: obs.ndvi,
    ndre: obs.ndre,
    ndmi: obs.ndmi,
    baseline_mean:  baselineData?.mean_ndvi  ?? tsData?.baseline_mean_ndvi  ?? null,
    baseline_upper: baselineData?.mean_ndvi != null && baselineData?.std_ndvi != null
      ? baselineData.mean_ndvi + baselineData.std_ndvi
      : tsData?.baseline_mean_ndvi != null && tsData?.baseline_std_ndvi != null
        ? tsData.baseline_mean_ndvi + tsData.baseline_std_ndvi
        : null,
    baseline_lower: baselineData?.mean_ndvi != null && baselineData?.std_ndvi != null
      ? Math.max(0, baselineData.mean_ndvi - baselineData.std_ndvi)
      : tsData?.baseline_mean_ndvi != null && tsData?.baseline_std_ndvi != null
        ? Math.max(0, tsData.baseline_mean_ndvi - tsData.baseline_std_ndvi)
        : null,
  }));

  const hasBaseline = chartData.some(d => d.baseline_mean != null);

  return (
    <div className="space-y-3">
      {/* Controls row */}
      <div className="flex items-center gap-2 flex-wrap">
        {TIME_OPTIONS.map(opt => (
          <button
            key={opt.days}
            onClick={() => setDays(opt.days)}
            className={clsx(
              "text-xs px-3 py-1 rounded-lg transition-colors",
              days === opt.days
                ? "bg-brand-700/40 text-brand-300 border border-brand-700/50"
                : "text-slate-400 hover:text-slate-200 hover:bg-surface"
            )}
          >
            {opt.label}
          </button>
        ))}

        <div className="ml-auto flex items-center gap-3">
          {chartData.length > 0 && <NDVITrend data={chartData} />}
          {tsData && (
            <span className="text-xs text-slate-500">
              {tsData.count} observations
            </span>
          )}
        </div>
      </div>

      {/* Chart */}
      {tsLoading ? (
        <div className="h-60 bg-surface rounded-lg animate-pulse" />
      ) : (
        <NDVIChart
          data={chartData}
          showBaseline={hasBaseline}
          height={240}
        />
      )}

      {/* Baseline note */}
      {hasBaseline && (
        <div className="text-[11px] text-slate-500 flex items-center gap-1.5">
          <span className="w-6 h-px bg-slate-600 inline-block" />
          Dashed line = historical mean · shaded band = ±1 standard deviation
        </div>
      )}

      {/* Data quality + demo notice */}
      {tsData?.data_quality_note && (
        <div className="text-xs text-yellow-500/80 bg-yellow-900/20 border border-yellow-800/30 rounded px-2.5 py-1.5">
          {tsData.data_quality_note}
        </div>
      )}
      {tsData?.observations?.[0]?.is_demo && (
        <div className="text-[10px] text-yellow-500/60 flex items-center gap-1.5">
          <FlaskConical size={10} />
          Synthetic demo data — not real satellite imagery
        </div>
      )}
    </div>
  );
}
