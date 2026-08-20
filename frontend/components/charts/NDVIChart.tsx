"use client";

import {
  ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend, ReferenceLine,
} from "recharts";
import { format } from "date-fns";

export interface NDVIDataPoint {
  date: string;
  ndvi?: number | null;
  ndre?: number | null;
  ndmi?: number | null;
  // Baseline overlay: mean ± std band
  baseline_mean?: number | null;
  baseline_upper?: number | null;  // mean + std
  baseline_lower?: number | null;  // mean - std
}

interface Props {
  data: NDVIDataPoint[];
  showBaseline?: boolean;
  showNDRE?: boolean;
  showNDMI?: boolean;
  height?: number;
}

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="card text-xs py-2 px-3 space-y-1 min-w-[160px]">
      <div className="text-slate-300 font-medium mb-1.5">
        {label ? format(new Date(label), "dd MMM yyyy") : ""}
      </div>
      {payload.map((p: any) => {
        if (p.value == null) return null;
        // Skip the band area series from tooltip
        if (p.dataKey === "baseline_upper" || p.dataKey === "baseline_lower") return null;
        return (
          <div key={p.dataKey} className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full flex-shrink-0" style={{ backgroundColor: p.color }} />
            <span className="text-slate-400">{p.name}:</span>
            <span className="text-slate-200 font-medium">
              {typeof p.value === "number" ? p.value.toFixed(3) : "—"}
            </span>
          </div>
        );
      })}
    </div>
  );
};

export function NDVIChart({
  data,
  showBaseline = true,
  showNDRE = true,
  showNDMI = true,
  height = 240,
}: Props) {
  if (!data?.length) {
    return (
      <div
        className="flex items-center justify-center text-slate-500 text-sm bg-surface rounded-lg"
        style={{ height }}
      >
        No satellite observations available. Run analysis to generate data.
      </div>
    );
  }

  // Build band data: [baseline_lower, baseline_upper - baseline_lower] for Area fill
  const chartData = data.map(d => ({
    ...d,
    // Area chart needs [low, high] encoded as [start, range]
    _band_start: d.baseline_lower ?? null,
    _band_range:
      d.baseline_upper != null && d.baseline_lower != null
        ? d.baseline_upper - d.baseline_lower
        : null,
  }));

  const hasBaseline = showBaseline && data.some(d => d.baseline_mean != null);
  const hasBand     = hasBaseline && data.some(d => d.baseline_upper != null);

  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={chartData} margin={{ top: 4, right: 12, left: -16, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#334155" />

        <XAxis
          dataKey="date"
          tick={{ fill: "#94a3b8", fontSize: 11 }}
          tickFormatter={v => (v ? format(new Date(v), "dd MMM") : "")}
        />
        <YAxis
          domain={[-0.15, 1]}
          tick={{ fill: "#94a3b8", fontSize: 11 }}
          tickCount={6}
        />

        <Tooltip content={<CustomTooltip />} />

        <Legend
          wrapperStyle={{ fontSize: 11, color: "#94a3b8", paddingTop: 8 }}
        />

        {/* Baseline ±1 std shaded band */}
        {hasBand && (
          <Area
            dataKey="_band_start"
            name="Baseline band"
            stackId="band"
            stroke="none"
            fill="transparent"
            legendType="none"
            dot={false}
            activeDot={false}
            isAnimationActive={false}
          />
        )}
        {hasBand && (
          <Area
            dataKey="_band_range"
            name="Historical ±1σ"
            stackId="band"
            stroke="none"
            fill="#475569"
            fillOpacity={0.25}
            dot={false}
            activeDot={false}
            isAnimationActive={false}
          />
        )}

        {/* Historical mean baseline */}
        {hasBaseline && (
          <Line
            type="monotone"
            dataKey="baseline_mean"
            name="Historical mean"
            stroke="#64748b"
            strokeWidth={1.5}
            strokeDasharray="4 2"
            dot={false}
            activeDot={false}
            isAnimationActive={false}
          />
        )}

        {/* NDMI */}
        {showNDMI && (
          <Line
            type="monotone"
            dataKey="ndmi"
            name="NDMI"
            stroke="#06b6d4"
            strokeWidth={1.5}
            dot={{ r: 2, fill: "#06b6d4", strokeWidth: 0 }}
            connectNulls={false}
          />
        )}

        {/* NDRE */}
        {showNDRE && (
          <Line
            type="monotone"
            dataKey="ndre"
            name="NDRE"
            stroke="#3b82f6"
            strokeWidth={1.5}
            dot={{ r: 2, fill: "#3b82f6", strokeWidth: 0 }}
            connectNulls={false}
          />
        )}

        {/* NDVI — always shown, on top */}
        <Line
          type="monotone"
          dataKey="ndvi"
          name="NDVI"
          stroke="#22c55e"
          strokeWidth={2.5}
          dot={{ r: 3.5, fill: "#22c55e", strokeWidth: 0 }}
          activeDot={{ r: 5, fill: "#22c55e" }}
          connectNulls={false}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
