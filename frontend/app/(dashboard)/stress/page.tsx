"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { useFields } from "@/services/fieldService";
import { MapLegend } from "@/components/map/MapLegend";
import { clsx } from "clsx";

const FieldMap = dynamic(() => import("@/components/map/FieldMap"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full bg-surface flex items-center justify-center text-slate-400 rounded-xl">
      Loading map...
    </div>
  ),
});

type StressFilter = "" | "HEALTHY" | "MILD_STRESS" | "MODERATE_STRESS" | "SEVERE_STRESS" | "NO_DATA";

const FILTER_CHIPS: { label: string; value: StressFilter; color: string; bg: string }[] = [
  { label: "All",      value: "",                color: "text-slate-300", bg: "bg-slate-700/40 border-slate-600/50" },
  { label: "Healthy",  value: "HEALTHY",         color: "text-green-300", bg: "bg-green-900/30 border-green-700/50" },
  { label: "Mild",     value: "MILD_STRESS",     color: "text-yellow-300", bg: "bg-yellow-900/30 border-yellow-700/50" },
  { label: "Moderate", value: "MODERATE_STRESS", color: "text-orange-300", bg: "bg-orange-900/30 border-orange-700/50" },
  { label: "Severe",   value: "SEVERE_STRESS",   color: "text-red-300",   bg: "bg-red-900/30 border-red-700/50" },
  { label: "No Data",  value: "NO_DATA",         color: "text-slate-400", bg: "bg-slate-800/50 border-slate-700/50" },
];

function StressChip({
  chip,
  count,
  active,
  onClick,
}: {
  chip: (typeof FILTER_CHIPS)[0];
  count?: number;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={clsx(
        "flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border transition-all",
        chip.color,
        active
          ? `${chip.bg} ring-1 ring-offset-0 ring-current/30 scale-105`
          : "bg-surface-card border-surface-border text-slate-400 hover:border-slate-500"
      )}
      aria-pressed={active}
    >
      {chip.label}
      {count !== undefined && (
        <span
          className={clsx(
            "rounded-full px-1.5 py-0.5 text-[10px] font-semibold leading-none",
            active ? "bg-current/20" : "bg-slate-700 text-slate-300"
          )}
        >
          {count}
        </span>
      )}
    </button>
  );
}

export default function StressMonitorPage() {
  const [activeFilter, setActiveFilter] = useState<StressFilter>("");
  const [district, setDistrict] = useState("");

  // Counts per stress class for badge display.
  // Backend caps page_size at 100 (see fields.py); a request above that
  // 422s, which silently broke these counts on every load.
  const { data: allFields } = useFields({ page_size: 100 });

  const countByClass = (cls: StressFilter) => {
    if (!cls || !allFields?.items) return undefined;
    return allFields.items.filter(f => (f.latest_stress_class ?? "NO_DATA") === cls).length;
  };

  const mapFilters = {
    stress_class: activeFilter || undefined,
    district: district || undefined,
  };

  return (
    <div className="h-[calc(100vh-7rem)] flex flex-col gap-4">
      {/* Header */}
      <div className="flex items-start justify-between flex-wrap gap-3 flex-shrink-0">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">Stress Monitor</h1>
          <p className="text-slate-400 text-sm mt-1">
            Real-time crop stress detection across all monitored fields.
          </p>
        </div>
        <input
          type="text"
          placeholder="Filter by district..."
          value={district}
          onChange={e => setDistrict(e.target.value)}
          className="input w-40 text-sm h-8 py-0"
        />
      </div>

      {/* Stress filter chips */}
      <div className="flex items-center gap-2 flex-wrap flex-shrink-0">
        {FILTER_CHIPS.map(chip => (
          <StressChip
            key={chip.value}
            chip={chip}
            count={countByClass(chip.value)}
            active={activeFilter === chip.value}
            onClick={() => setActiveFilter(chip.value === activeFilter ? "" : chip.value)}
          />
        ))}
        {allFields && (
          <span className="text-xs text-slate-500 ml-auto">
            {allFields.total} total fields
          </span>
        )}
      </div>

      {/* Map */}
      <div className="relative flex-1 rounded-xl overflow-hidden border border-surface-border min-h-0">
        <FieldMap filters={mapFilters} />
        <MapLegend />
      </div>
    </div>
  );
}
