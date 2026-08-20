"use client";

import { useFields } from "@/services/fieldService";
import { StressBadge } from "@/components/ui/StressBadge";
import { HealthScoreGauge } from "@/components/ui/HealthScoreGauge";
import Link from "next/link";
import { MapPin, Sprout, Calendar, FlaskConical, Map as MapIcon, ChevronLeft, ChevronRight } from "lucide-react";
import { format } from "date-fns";

interface Props {
  params?: Record<string, string | undefined>;
  page?: number;
  onPageChange?: (page: number) => void;
}

export function FieldList({ params, page = 1, onPageChange }: Props) {
  const { data, isLoading, error } = useFields(params);

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array(6).fill(0).map((_, i) => (
          <div key={i} className="card h-20 animate-pulse" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="card text-red-400 text-sm">
        Failed to load fields. Check your connection and authentication.
      </div>
    );
  }

  const fields = data?.items ?? [];

  if (!fields.length) {
    return (
      <div className="card text-slate-500 text-sm py-8 text-center">
        No fields found. Click <strong className="text-slate-300">+ Add Field</strong> to get started.
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {/* Table header */}
      <div className="grid grid-cols-12 gap-4 px-4 py-2 text-xs text-slate-500 uppercase tracking-wider">
        <div className="col-span-4">Field</div>
        <div className="col-span-2">Crop</div>
        <div className="col-span-2">Location</div>
        <div className="col-span-1">Area</div>
        <div className="col-span-2">Stress</div>
        <div className="col-span-1">Score</div>
      </div>

      {fields.map((field) => (
        <div key={field.id} className="relative">
        <Link
          href={`/maps?field=${field.id}`}
          title="View on map"
          className="absolute top-3 right-3 z-10 p-1.5 rounded-md text-slate-500 hover:text-brand-400 hover:bg-surface transition-colors"
        >
          <MapIcon size={13} />
        </Link>
        <Link
          href={`/fields/${field.id}`}
          className="card-hover grid grid-cols-12 gap-4 items-center"
        >
          {/* Field name */}
          <div className="col-span-4">
            <div className="flex items-center gap-2">
              <div className="text-sm font-medium text-slate-100 truncate">
                {field.field_name}
              </div>
              {field.is_demo && (
                <span title="Demo data" className="flex-shrink-0">
                  <FlaskConical size={11} className="text-yellow-400" />
                </span>
              )}
            </div>
            {field.latest_prediction_date && (
              <div className="text-xs text-slate-500 mt-0.5">
                Updated {format(new Date(field.latest_prediction_date), "dd MMM")}
              </div>
            )}
          </div>

          {/* Crop */}
          <div className="col-span-2 flex items-center gap-1.5">
            <Sprout size={12} className="text-brand-500 flex-shrink-0" />
            <span className="text-sm text-slate-300 truncate">
              {field.crop ?? "—"}
            </span>
          </div>

          {/* Location */}
          <div className="col-span-2 flex items-center gap-1.5">
            <MapPin size={12} className="text-slate-500 flex-shrink-0" />
            <span className="text-sm text-slate-400 truncate">
              {field.district ?? "—"}
            </span>
          </div>

          {/* Area */}
          <div className="col-span-1 text-sm text-slate-400">
            {field.area_ha ? `${field.area_ha} ha` : "—"}
          </div>

          {/* Stress */}
          <div className="col-span-2">
            {field.latest_stress_class ? (
              <StressBadge stressClass={field.latest_stress_class} size="sm" />
            ) : (
              <span className="text-xs text-slate-500">No data</span>
            )}
          </div>

          {/* Health score */}
          <div className="col-span-1">
            {field.latest_health_score != null ? (
              <HealthScoreGauge score={field.latest_health_score} size={48} />
            ) : (
              <span className="text-xs text-slate-500">—</span>
            )}
          </div>
        </Link>
        </div>
      ))}

      {/* Pagination */}
      {data && (
        <div className="flex items-center justify-between pt-3">
          <div className="text-xs text-slate-500">
            Showing {fields.length ? (page - 1) * data.page_size + 1 : 0}
            –{(page - 1) * data.page_size + fields.length} of {data.total} fields
          </div>
          {data.pages > 1 && (
            <div className="flex items-center gap-2">
              <button
                onClick={() => onPageChange?.(Math.max(1, page - 1))}
                disabled={page <= 1}
                className="flex items-center gap-1 text-xs px-2.5 py-1.5 rounded-lg border border-surface-border text-slate-300 hover:bg-surface disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <ChevronLeft size={13} />
                Previous
              </button>
              <span className="text-xs text-slate-500 px-1">
                Page {page} of {data.pages}
              </span>
              <button
                onClick={() => onPageChange?.(Math.min(data.pages, page + 1))}
                disabled={page >= data.pages}
                className="flex items-center gap-1 text-xs px-2.5 py-1.5 rounded-lg border border-surface-border text-slate-300 hover:bg-surface disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Next
                <ChevronRight size={13} />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
