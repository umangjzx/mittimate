"use client";

import { useState } from "react";
import { useFieldAIInsight } from "@/services/fieldService";
import { Sparkles, Loader2, AlertCircle } from "lucide-react";

interface Props {
  fieldId: string;
}

export function AIInsightCard({ fieldId }: Props) {
  const [requested, setRequested] = useState(false);
  const { data, isLoading, isFetching } = useFieldAIInsight(fieldId, requested);

  if (!requested) {
    return (
      <button
        onClick={() => setRequested(true)}
        className="w-full flex items-center justify-center gap-2 py-3 rounded-lg border border-dashed border-surface-border text-slate-400 hover:border-brand-700/50 hover:text-brand-400 transition-colors text-sm"
      >
        <Sparkles size={14} />
        Generate AI Summary
      </button>
    );
  }

  if (isLoading || isFetching) {
    return (
      <div className="flex items-center gap-2 text-slate-500 text-sm py-3">
        <Loader2 size={14} className="animate-spin" />
        Generating summary from this field's computed data…
      </div>
    );
  }

  if (!data?.available) {
    return (
      <div className="flex items-start gap-2 text-slate-500 text-xs py-2">
        <AlertCircle size={13} className="mt-0.5 flex-shrink-0" />
        {data?.reason ?? "AI narrative unavailable."}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wide text-brand-400">
        <Sparkles size={11} />
        AI-Generated Summary · {data.model}
      </div>
      <p className="text-sm text-slate-300 leading-relaxed">{data.narrative}</p>
      <p className="text-[10px] text-slate-600">
        Generated from this field's real computed values shown above — the model narrates
        existing numbers, it does not calculate them.
      </p>
    </div>
  );
}
