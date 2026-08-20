"use client";

import { Suspense, useState } from "react";
import { FieldList } from "@/features/fields/FieldList";
import { FieldFilters, FieldFiltersState } from "@/features/fields/FieldFilters";

export function FieldsPageClient() {
  const [filters, setFilters] = useState<FieldFiltersState>({});
  const [page, setPage] = useState(1);

  const handleFiltersChange = (next: FieldFiltersState) => {
    setFilters(next);
    setPage(1); // Changing filters invalidates the current page number.
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">Fields</h1>
          <p className="text-slate-400 text-sm mt-1">
            Manage and monitor all agricultural fields.
          </p>
        </div>
        <a href="/fields/new" className="btn-primary text-sm">
          + Add Field
        </a>
      </div>

      <FieldFilters filters={filters} onChange={handleFiltersChange} />

      <Suspense fallback={
        <div className="space-y-3">
          {Array(8).fill(0).map((_, i) => (
            <div key={i} className="card h-20 animate-pulse" />
          ))}
        </div>
      }>
        <FieldList
          params={{ ...filters, page: String(page) } as Record<string, string | undefined>}
          page={page}
          onPageChange={setPage}
        />
      </Suspense>
    </div>
  );
}
