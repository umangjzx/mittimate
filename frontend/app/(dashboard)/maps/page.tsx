"use client";

import dynamic from "next/dynamic";
import { useMemo, useState, useEffect, useRef, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { MapFilters, type Filters } from "@/components/map/MapFilters";
import { MapLegend } from "@/components/map/MapLegend";
import { useFields } from "@/services/fieldService";
import { StressBadge } from "@/components/ui/StressBadge";
import { clsx } from "clsx";
import Link from "next/link";
import { ExternalLink } from "lucide-react";

// Leaflet must be dynamically imported (no SSR) due to window dependency
const FieldMap = dynamic(() => import("@/components/map/FieldMap"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full bg-surface flex items-center justify-center text-slate-400 rounded-xl">
      Loading map...
    </div>
  ),
});

function MapsPageInner() {
  const searchParams = useSearchParams();
  const initialFieldId = searchParams.get("field");

  const [filters, setFilters] = useState<Filters>({
    district: "",
    crop: "",
    stressClass: "",
  });
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(initialFieldId);
  const [flyToFieldId, setFlyToFieldId] = useState<string | null>(initialFieldId);

  const { data: fieldsData, isLoading } = useFields({
    district: filters.district || undefined,
    crop: filters.crop || undefined,
    stress_class: filters.stressClass || undefined,
    page_size: 100,
  });
  const fields = useMemo(() => fieldsData?.items ?? [], [fieldsData]);
  const selectedField = fields.find((f) => f.id === selectedFieldId);

  const rowRefs = useRef<Record<string, HTMLDivElement | null>>({});

  useEffect(() => {
    if (selectedFieldId && rowRefs.current[selectedFieldId]) {
      rowRefs.current[selectedFieldId]?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }, [selectedFieldId]);

  function selectFromTable(id: string) {
    setSelectedFieldId(id);
    setFlyToFieldId(id);
  }

  function selectFromMap(id: string) {
    setSelectedFieldId(id);
    // Don't re-trigger a fly animation for a click that originated on the map itself.
  }

  return (
    <div className="h-[calc(100vh-7rem)] flex flex-col gap-3">
      <div className="flex items-center justify-between flex-shrink-0">
        <h1 className="text-2xl font-semibold text-slate-100">Field Map</h1>
        <MapFilters filters={filters} onChange={setFilters} />
      </div>

      <div className="flex-1 flex gap-3 min-h-0">
        {/* Synced field table */}
        <div className="w-80 flex-shrink-0 flex flex-col bg-surface-card border border-surface-border rounded-xl overflow-hidden">
          <div className="px-3 py-2.5 border-b border-surface-border text-xs uppercase tracking-wide text-slate-500 flex items-center justify-between">
            <span>Fields ({fields.length})</span>
          </div>
          <div className="flex-1 overflow-y-auto">
            {isLoading ? (
              <div className="p-3 space-y-2">
                {Array(6).fill(0).map((_, i) => <div key={i} className="h-14 bg-surface rounded animate-pulse" />)}
              </div>
            ) : fields.length === 0 ? (
              <div className="p-4 text-sm text-slate-500 text-center">No fields match these filters.</div>
            ) : (
              fields.map((f) => (
                <div
                  key={f.id}
                  ref={(el) => { rowRefs.current[f.id] = el; }}
                  onClick={() => selectFromTable(f.id)}
                  className={clsx(
                    "px-3 py-2.5 border-b border-surface-border/60 cursor-pointer transition-colors",
                    selectedFieldId === f.id ? "bg-brand-900/20 border-l-2 border-l-yellow-400" : "hover:bg-surface"
                  )}
                >
                  <div className="text-sm font-medium text-slate-100 truncate">{f.field_name}</div>
                  <div className="text-xs text-slate-500 mt-0.5">{f.crop ?? "—"} · {f.district ?? "—"}</div>
                  <div className="mt-1.5 flex items-center justify-between">
                    {f.latest_stress_class ? (
                      <StressBadge stressClass={f.latest_stress_class} size="sm" />
                    ) : (
                      <span className="text-[10px] text-slate-600">No data</span>
                    )}
                    <span className="text-xs text-slate-400">
                      {f.latest_health_score != null ? `${f.latest_health_score}/100` : "—"}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Selected field quick panel */}
          {selectedField && (
            <div className="border-t border-surface-border p-3 bg-surface/50 flex-shrink-0">
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs uppercase tracking-wide text-slate-500">Selected</span>
                <Link
                  href={`/fields/${selectedField.id}`}
                  className="text-xs text-brand-400 hover:text-brand-300 flex items-center gap-1"
                >
                  Details <ExternalLink size={11} />
                </Link>
              </div>
              <div className="text-sm font-medium text-slate-100">{selectedField.field_name}</div>
              <div className="text-xs text-slate-400 mt-0.5">
                {selectedField.area_ha ? `${selectedField.area_ha} ha` : "—"} · {selectedField.crop ?? "—"}
              </div>
            </div>
          )}
        </div>

        {/* Map */}
        <div className="relative flex-1 rounded-xl overflow-hidden border border-surface-border">
          <FieldMap
            filters={filters}
            selectedFieldId={selectedFieldId}
            onSelectField={selectFromMap}
            flyToFieldId={flyToFieldId}
          />
          <MapLegend />
        </div>
      </div>
    </div>
  );
}

export default function MapsPage() {
  return (
    <Suspense fallback={<div className="h-[calc(100vh-7rem)] bg-surface rounded-xl animate-pulse" />}>
      <MapsPageInner />
    </Suspense>
  );
}
