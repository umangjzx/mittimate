"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/services/api";
import { Brain, CheckCircle, Clock } from "lucide-react";

export default function ModelsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["models"],
    queryFn: async () => {
      const res = await apiClient.get("/system/models");
      return res.data;
    },
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Models</h1>
        <p className="text-slate-400 text-sm mt-1">
          Registered ML model versions and their performance metadata.
        </p>
      </div>

      <div className="card">
        <h2 className="section-heading flex items-center gap-2">
          <Brain size={16} className="text-brand-400" />
          Active Model Versions
        </h2>

        {isLoading ? (
          <div className="space-y-2">
            {[1, 2].map((i) => (
              <div key={i} className="h-12 bg-surface rounded animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="space-y-2">
            {/* Phase 1 placeholder — real models registered after training */}
            <div className="flex items-center justify-between p-3 bg-surface rounded-lg">
              <div className="flex items-center gap-3">
                <Clock size={14} className="text-yellow-400" />
                <div>
                  <div className="text-sm font-medium text-slate-200">
                    Stress Classifier (Rule-Based)
                  </div>
                  <div className="text-xs text-slate-500">Version: RULE-BASED-v1.0</div>
                </div>
              </div>
              <span className="text-xs bg-yellow-900/30 text-yellow-400 border border-yellow-700/50 px-2 py-0.5 rounded-full">
                Phase 1 Baseline
              </span>
            </div>

            <div className="flex items-center justify-between p-3 bg-surface rounded-lg">
              <div className="flex items-center gap-3">
                <CheckCircle size={14} className="text-brand-400" />
                <div>
                  <div className="text-sm font-medium text-slate-200">
                    Random Forest Classifier (Distilled)
                  </div>
                  <div className="text-xs text-slate-500">
                    Version: RF-DISTILLED-v1 · CV macro F1 vs. Layer A: 0.74 ± 0.14
                  </div>
                </div>
              </div>
              <span className="text-xs bg-yellow-900/30 text-yellow-400 border border-yellow-700/50 px-2 py-0.5 rounded-full">
                Distilled, Not Field-Validated
              </span>
            </div>

            <div className="flex items-center justify-between p-3 bg-surface rounded-lg">
              <div className="flex items-center gap-3">
                <CheckCircle size={14} className="text-brand-400" />
                <div>
                  <div className="text-sm font-medium text-slate-200">
                    Recommendation Engine (Rule-Based)
                  </div>
                  <div className="text-xs text-slate-500">
                    Knowledge Base: v1.0.0 · 7 crop pairs
                  </div>
                </div>
              </div>
              <span className="text-xs bg-brand-900/30 text-brand-400 border border-brand-700/50 px-2 py-0.5 rounded-full">
                Active
              </span>
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <h2 className="section-heading">Model Information</h2>
        <p className="text-sm text-slate-400">
          See{" "}
          <a
            href="/docs/MODEL_CARD.md"
            className="text-brand-400 hover:text-brand-300 underline underline-offset-2"
          >
            MODEL_CARD.md
          </a>{" "}
          for full model documentation including limitations, validation strategy, and intended use.
        </p>
        <p className="text-xs text-slate-600 mt-2">
          The Random Forest above is distilled from Layer A&apos;s rule-based
          logic on real field observations — it is not yet validated against
          independent field ground truth. Training an independently-validated
          version requires real labeled field data. See{" "}
          <code className="bg-surface px-1 rounded">docs/ML_PIPELINE.md</code> for instructions.
        </p>
      </div>
    </div>
  );
}
