"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/services/api";
import { format } from "date-fns";

interface Props {
  fieldId: string;
}

interface StressPredictionRow {
  id: string;
  prediction_date: string;
  stress_class: string;
  health_score?: number | null;
  confidence?: number | null;
  is_demo: boolean;
}

const STRESS_DOT_COLORS: Record<string, string> = {
  HEALTHY: "#22c55e",
  MILD_STRESS: "#facc15",
  MODERATE_STRESS: "#f97316",
  SEVERE_STRESS: "#ef4444",
  NO_DATA: "#94a3b8",
};

export function StressTimeline({ fieldId }: Props) {
  const { data, isLoading } = useQuery({
    queryKey: ["stress-timeline", fieldId],
    queryFn: async () => {
      const res = await apiClient.get<StressPredictionRow[]>(`/fields/${fieldId}/health`, {
        params: { history: true },
      });
      return res.data;
    },
    enabled: !!fieldId,
  });

  if (isLoading) return <div className="h-24 bg-surface rounded animate-pulse" />;

  if (!data || data.length === 0) {
    return (
      <div className="text-slate-500 text-sm py-4 text-center">
        No stress history yet. Run analysis to start tracking.
      </div>
    );
  }

  // API returns most-recent-first; show chronologically left to right.
  const chronological = [...data].reverse();

  return (
    <div className="space-y-2">
      <div className="flex items-end gap-2 overflow-x-auto pb-2">
        {chronological.map((pred) => (
          <div key={pred.id} className="flex flex-col items-center gap-1 flex-shrink-0 w-9">
            <div
              className="w-3 h-3 rounded-full"
              style={{ backgroundColor: STRESS_DOT_COLORS[pred.stress_class] ?? "#94a3b8" }}
              title={`${pred.prediction_date} — ${pred.stress_class.replace(/_/g, " ")}${
                pred.health_score != null ? ` (${Math.round(pred.health_score)}/100)` : ""
              }`}
            />
            <span className="text-[9px] text-slate-500 whitespace-nowrap">
              {format(new Date(pred.prediction_date), "dd MMM")}
            </span>
          </div>
        ))}
      </div>
      <div className="flex items-center gap-3 flex-wrap text-[10px] text-slate-500">
        {Object.entries(STRESS_DOT_COLORS).map(([cls, color]) => (
          <span key={cls} className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
            {cls.replace(/_/g, " ")}
          </span>
        ))}
      </div>
    </div>
  );
}
