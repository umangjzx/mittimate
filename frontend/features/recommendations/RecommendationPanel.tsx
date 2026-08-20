"use client";

import { useFieldRecommendations } from "@/services/fieldService";
import { CheckCircle, ChevronDown, ChevronUp, AlertCircle } from "lucide-react";
import { useState } from "react";
import { clsx } from "clsx";

interface Props {
  fieldId: string;
}

const SCORE_COLOR = (score: number) =>
  score >= 80 ? "#22c55e" : score >= 60 ? "#facc15" : "#f97316";

export function RecommendationPanel({ fieldId }: Props) {
  const { data, isLoading } = useFieldRecommendations(fieldId);
  const [expanded, setExpanded] = useState<number | null>(0);

  if (isLoading) return <div className="h-48 bg-surface rounded animate-pulse" />;

  const recs = data?.recommendations ?? [];

  if (!recs.length) {
    return (
      <div className="text-slate-500 text-sm py-4 text-center">
        No recommendations available.
        <div className="text-xs mt-1">
          {data?.current_crop
            ? `No compatible intercrop pairs found for "${data.current_crop}".`
            : "Ensure the field has a crop assigned and analysis has been run."}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {/* Stress context */}
      {data?.stress_context && (
        <div className="text-xs text-slate-500 mb-3 flex items-center gap-1.5">
          <AlertCircle size={11} className="text-orange-400" />
          {data.stress_context}
        </div>
      )}

      {recs.map((rec: any, idx: number) => (
        <div
          key={rec.id}
          className={clsx(
            "rounded-lg border overflow-hidden transition-colors",
            expanded === idx
              ? "border-brand-700/50 bg-brand-900/10"
              : "border-surface-border bg-surface"
          )}
        >
          {/* Header */}
          <button
            onClick={() => setExpanded(expanded === idx ? null : idx)}
            className="w-full flex items-center justify-between p-3 text-left"
            aria-expanded={expanded === idx}
          >
            <div className="flex items-center gap-3">
              <span className="text-xs text-slate-500 w-5">#{rec.rank}</span>
              <div>
                <div className="text-sm font-semibold text-slate-100">
                  {rec.recommended_crop}
                </div>
                {rec.compatibility_score && (
                  <div
                    className="text-xs font-medium"
                    style={{ color: SCORE_COLOR(rec.compatibility_score) }}
                  >
                    {rec.compatibility_score}/100 suitability
                  </div>
                )}
              </div>
            </div>
            {expanded === idx ? (
              <ChevronUp size={14} className="text-slate-500" />
            ) : (
              <ChevronDown size={14} className="text-slate-500" />
            )}
          </button>

          {/* Expanded details */}
          {expanded === idx && (
            <div className="px-3 pb-3 space-y-2.5 border-t border-surface-border">
              {/* Why recommended */}
              {rec.reason_structured?.length > 0 && (
                <div className="space-y-1 pt-2">
                  <div className="text-[10px] uppercase text-slate-500 tracking-wider">Why recommended</div>
                  {rec.reason_structured.map((reason: string, i: number) => (
                    <div key={i} className="flex items-start gap-1.5 text-xs text-slate-300">
                      <CheckCircle size={10} className="text-brand-500 mt-0.5 flex-shrink-0" />
                      {reason}
                    </div>
                  ))}
                </div>
              )}

              {/* Expected benefits */}
              {rec.expected_benefits && (
                <div>
                  <div className="text-[10px] uppercase text-slate-500 tracking-wider mb-1">Expected Benefits</div>
                  <p className="text-xs text-slate-400 leading-relaxed">{rec.expected_benefits}</p>
                </div>
              )}

              {/* Stress alignment */}
              {rec.stress_alignment_note && (
                <div className="text-xs text-orange-400/80 flex items-start gap-1.5">
                  <AlertCircle size={10} className="mt-0.5 flex-shrink-0" />
                  {rec.stress_alignment_note}
                </div>
              )}

              {/* Confidence */}
              {rec.confidence && (
                <div className="text-[10px] text-slate-500">
                  Confidence: {Math.round(rec.confidence * 100)}%
                  {rec.is_demo && " · Demo data"}
                </div>
              )}
            </div>
          )}
        </div>
      ))}

      {/* Disclaimer */}
      <div className="text-[10px] text-slate-600 pt-1">
        {data?.disclaimer}
      </div>
    </div>
  );
}
