"use client";

import { useFieldHealth } from "@/services/fieldService";
import { CheckCircle, AlertCircle, Info } from "lucide-react";

interface Props {
  fieldId: string;
}

export function StressExplanationCard({ fieldId }: Props) {
  const { data: health, isLoading } = useFieldHealth(fieldId);

  if (isLoading) {
    return <div className="h-48 bg-surface rounded-lg animate-pulse" />;
  }

  if (!health?.explanation) {
    return (
      <div className="text-slate-500 text-sm py-4 text-center">
        Run analysis to generate stress explanation.
      </div>
    );
  }

  const exp = health.explanation;

  return (
    <div className="space-y-3">
      {/* Summary */}
      <div className="flex items-start gap-2">
        <Info size={14} className="text-brand-400 mt-0.5 flex-shrink-0" />
        <div>
          <div className="text-sm font-medium text-slate-200">
            Likely Driver: <span className="text-slate-100">{exp.likely_driver.replace(/_/g, " ")}</span>
          </div>
          {exp.confidence_pct && (
            <div className="text-xs text-slate-500 mt-0.5">
              Confidence: {exp.confidence_pct}%
            </div>
          )}
        </div>
      </div>

      {/* Evidence points */}
      <div className="space-y-2">
        {exp.main_evidence?.map((ev: any, i: number) => (
          <div key={i} className="flex items-start gap-2 text-xs bg-surface rounded-lg p-2.5">
            <CheckCircle size={12} className="text-brand-500 mt-0.5 flex-shrink-0" />
            <div>
              <span className="text-slate-300 font-medium">{ev.indicator}</span>
              {ev.value != null && (
                <span className="text-slate-400 ml-1">({ev.value.toFixed ? ev.value.toFixed(3) : ev.value})</span>
              )}
              <div className="text-slate-500 mt-0.5">{ev.interpretation}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Contextual note */}
      {exp.contextual_note && (
        <div className="flex items-start gap-2 text-xs text-orange-400 bg-orange-900/20 rounded-lg p-2.5 border border-orange-800/30">
          <AlertCircle size={12} className="flex-shrink-0 mt-0.5" />
          {exp.contextual_note}
        </div>
      )}

      {/* Disclaimer */}
      <div className="text-[10px] text-slate-600 border-t border-surface-border pt-2">
        {exp.disclaimer}
      </div>
    </div>
  );
}
