"use client";

import { useFields } from "@/services/fieldService";
import { StressBadge } from "@/components/ui/StressBadge";
import Link from "next/link";

export function TopRiskFields() {
  const { data, isLoading } = useFields({
    stress_class: "MODERATE_STRESS",
    page_size: 6,
  });

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array(4).fill(0).map((_, i) => (
          <div key={i} className="h-14 bg-surface rounded animate-pulse" />
        ))}
      </div>
    );
  }

  const fields = data?.items ?? [];

  if (!fields.length) {
    return (
      <div className="text-slate-500 text-sm py-4 text-center">
        No high-risk fields detected.
        <br />
        <span className="text-xs">Run analysis to populate.</span>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {fields.map((field) => (
        <Link
          key={field.id}
          href={`/fields/${field.id}`}
          className="flex items-center justify-between p-2.5 rounded-lg hover:bg-surface transition-colors group"
        >
          <div className="min-w-0">
            <div className="text-sm font-medium text-slate-200 truncate group-hover:text-brand-300 transition-colors">
              {field.field_name}
            </div>
            <div className="text-xs text-slate-500">
              {field.crop ?? "—"} · {field.district ?? "—"}
            </div>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0 ml-2">
            {field.latest_stress_class && (
              <StressBadge stressClass={field.latest_stress_class} size="sm" />
            )}
            {field.latest_health_score != null && (
              <span className="text-xs font-semibold text-slate-300">
                {Math.round(field.latest_health_score)}
              </span>
            )}
          </div>
        </Link>
      ))}
    </div>
  );
}
