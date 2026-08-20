"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/services/api";
import { AlertTriangle, CheckCircle, ChevronDown, ChevronUp, Info, XCircle } from "lucide-react";
import { clsx } from "clsx";

const STATUS_STYLES: Record<string, { color: string; bg: string; icon: React.ElementType }> = {
  valid:       { color: "#22c55e", bg: "bg-brand-900/20 border-brand-700/40",   icon: CheckCircle },
  incomplete:  { color: "#facc15", bg: "bg-yellow-900/20 border-yellow-700/40", icon: AlertTriangle },
  suspicious:  { color: "#f97316", bg: "bg-orange-900/20 border-orange-700/40", icon: AlertTriangle },
  stale:       { color: "#f97316", bg: "bg-orange-900/20 border-orange-700/40", icon: AlertTriangle },
  insufficient:{ color: "#f97316", bg: "bg-orange-900/20 border-orange-700/40", icon: AlertTriangle },
  invalid:     { color: "#ef4444", bg: "bg-red-900/20 border-red-700/40",       icon: XCircle },
  missing:     { color: "#ef4444", bg: "bg-red-900/20 border-red-700/40",       icon: XCircle },
};

function StatusBadge({ status }: { status: string }) {
  const s = STATUS_STYLES[status] ?? { color: "#94a3b8", bg: "bg-surface border-surface-border", icon: Info };
  const Icon = s.icon;
  return (
    <span
      className={clsx("inline-flex items-center gap-1 text-[10px] uppercase tracking-wide px-2 py-0.5 rounded-full border", s.bg)}
      style={{ color: s.color }}
    >
      <Icon size={10} />
      {status}
    </span>
  );
}

function CategoryDetail({ category }: { category: string }) {
  const { data, isLoading } = useQuery({
    queryKey: ["data-quality-detail", category],
    queryFn: async () => {
      const res = await apiClient.get(`/system/data-quality/${category}`);
      return res.data;
    },
  });

  if (isLoading) {
    return <div className="space-y-2 pt-3">{Array(3).fill(0).map((_, i) => <div key={i} className="h-9 bg-surface rounded animate-pulse" />)}</div>;
  }

  const rows = data?.rows ?? [];
  if (rows.length === 0) {
    return <div className="text-sm text-slate-500 py-4 text-center">No records for this category yet.</div>;
  }

  const columns = Object.keys(rows[0]).filter((k) => k !== "status" && k !== "reason");

  return (
    <div className="pt-3 border-t border-surface-border overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="text-left text-slate-500 uppercase tracking-wide">
            {columns.map((c) => (
              <th key={c} className="pb-2 pr-4 font-medium whitespace-nowrap">{c.replace(/_/g, " ")}</th>
            ))}
            <th className="pb-2 pr-4 font-medium">Status</th>
            <th className="pb-2 font-medium">Why</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row: any, i: number) => (
            <tr key={i} className="border-t border-surface-border/60">
              {columns.map((c) => (
                <td key={c} className="py-2 pr-4 text-slate-300 whitespace-nowrap">
                  {row[c] === null || row[c] === undefined
                    ? "—"
                    : typeof row[c] === "boolean"
                    ? (row[c] ? "Yes" : "No")
                    : typeof row[c] === "number"
                    ? Number.isInteger(row[c]) ? row[c] : row[c].toFixed(2)
                    : String(row[c]).length > 28 ? String(row[c]).slice(0, 26) + "…" : String(row[c])}
                </td>
              ))}
              <td className="py-2 pr-4"><StatusBadge status={row.status} /></td>
              <td className="py-2 text-slate-500 max-w-xs">{row.reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {data?.total_shown && (
        <p className="text-[11px] text-slate-600 mt-2">Showing {data.total_shown} record(s).</p>
      )}
    </div>
  );
}

export default function DataQualityPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["data-quality"],
    queryFn: async () => {
      const res = await apiClient.get("/system/data-quality");
      return res.data;
    },
  });

  const [expanded, setExpanded] = useState<string | null>(null);
  const quality = data?.overall_quality_pct ?? null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Data Quality</h1>
        <p className="text-slate-400 text-sm mt-1">
          System-wide data completeness and quality monitoring. Click a category to see the
          underlying records and why each one passed or failed.
        </p>
      </div>

      {/* Overall score */}
      <div className="card flex items-center gap-6">
        <div className="w-16 h-16 rounded-full border-4 border-brand-600 flex items-center justify-center">
          <span className="text-xl font-bold text-brand-300">
            {quality != null ? `${Math.round(quality)}%` : "—"}
          </span>
        </div>
        <div>
          <div className="text-lg font-semibold text-slate-100">
            Overall Data Quality
          </div>
          <div className="text-sm text-slate-400 mt-0.5">
            {data?.total_fields ?? 0} fields · {data?.total_observations ?? 0} satellite observations
          </div>
        </div>
      </div>

      {/* Check results — clickable, expand to real drill-down */}
      <div className="card space-y-3">
        <h2 className="section-heading">Quality Checks</h2>
        {isLoading ? (
          <div className="space-y-2">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-10 bg-surface rounded animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="space-y-2">
            {(data?.checks ?? []).map((check: any) => {
              const isOpen = expanded === check.check;
              return (
                <div
                  key={check.check}
                  className={clsx(
                    "rounded-lg border overflow-hidden transition-colors",
                    isOpen ? "border-brand-700/50 bg-brand-900/10" : "border-surface-border bg-surface"
                  )}
                >
                  <button
                    onClick={() => setExpanded(isOpen ? null : check.check)}
                    className="w-full flex items-center gap-3 p-3 text-left"
                    aria-expanded={isOpen}
                  >
                    {check.passed ? (
                      <CheckCircle size={14} className="text-brand-500 flex-shrink-0" />
                    ) : (
                      <AlertTriangle size={14} className="text-orange-400 flex-shrink-0" />
                    )}
                    <div className="flex-1">
                      <div className="text-sm text-slate-200 font-medium">
                        {check.label ?? check.check.replace(/_/g, " ")}
                      </div>
                      {check.message && (
                        <div className="text-xs text-slate-500">{check.message}</div>
                      )}
                    </div>
                    <span
                      className={`text-xs px-2 py-0.5 rounded-full ${
                        check.passed
                          ? "bg-brand-900/30 text-brand-400 border border-brand-700/50"
                          : "bg-orange-900/30 text-orange-400 border border-orange-700/50"
                      }`}
                    >
                      {check.passed ? "Pass" : "Warning"}
                    </span>
                    {check.drilldown && (
                      isOpen
                        ? <ChevronUp size={14} className="text-slate-500 flex-shrink-0" />
                        : <ChevronDown size={14} className="text-slate-500 flex-shrink-0" />
                    )}
                  </button>
                  {isOpen && check.drilldown && (
                    <div className="px-3 pb-3">
                      <CategoryDetail category={check.check} />
                    </div>
                  )}
                </div>
              );
            })}

            {(!data?.checks || data.checks.length === 0) && (
              <div className="text-slate-500 text-sm py-4 text-center">
                No quality check data yet. Run field analysis to populate.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
