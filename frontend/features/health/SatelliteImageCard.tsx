"use client";

import { useState } from "react";
import { useFieldSatelliteImage } from "@/services/fieldService";
import { Image as ImageIcon, Loader2, AlertCircle, Satellite } from "lucide-react";
import { clsx } from "clsx";

export function SatelliteImageCard({ fieldId }: { fieldId: string }) {
  const [requested, setRequested] = useState(false);
  const [style, setStyle] = useState<"true_color" | "ndvi">("true_color");
  const { data, isLoading, isFetching } = useFieldSatelliteImage(fieldId, style, requested);

  if (!requested) {
    return (
      <button
        onClick={() => setRequested(true)}
        className="w-full flex items-center justify-center gap-2 py-3 rounded-lg border border-dashed border-surface-border text-slate-400 hover:border-brand-700/50 hover:text-brand-400 transition-colors text-sm"
      >
        <ImageIcon size={14} />
        Load Satellite Image
      </button>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        {(["true_color", "ndvi"] as const).map((s) => (
          <button
            key={s}
            onClick={() => setStyle(s)}
            className={clsx(
              "text-xs px-2.5 py-1 rounded-full border transition-colors",
              style === s
                ? "bg-brand-900/30 text-brand-400 border-brand-700/50"
                : "bg-surface text-slate-400 border-surface-border hover:text-slate-200"
            )}
          >
            {s === "true_color" ? "True Color" : "NDVI"}
          </button>
        ))}
      </div>

      {(isLoading || isFetching) && (
        <div className="h-64 flex flex-col items-center justify-center gap-2 bg-surface rounded-lg text-slate-500 text-sm">
          <Loader2 size={18} className="animate-spin" />
          Rendering from Google Earth Engine…
        </div>
      )}

      {!isLoading && !isFetching && data && !data.available && (
        <div className="flex items-start gap-2 text-slate-500 text-xs py-4 px-3 bg-surface rounded-lg">
          <AlertCircle size={13} className="mt-0.5 flex-shrink-0" />
          {data.reason ?? "Satellite image unavailable."}
        </div>
      )}

      {!isLoading && !isFetching && data?.available && (
        <div className="space-y-2">
          <img
            src={data.url}
            alt={`${style} satellite composite`}
            className="w-full rounded-lg border border-surface-border"
          />
          <div className="flex items-center gap-1.5 text-[10px] text-slate-500">
            <Satellite size={10} />
            {data.source} · {data.date_range_start} to {data.date_range_end}
          </div>
        </div>
      )}
    </div>
  );
}
