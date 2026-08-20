"use client";

import { Search } from "lucide-react";

export interface FieldFiltersState {
  search?: string;
  district?: string;
  crop?: string;
  stress_class?: string;
}

interface Props {
  filters: FieldFiltersState;
  onChange: (filters: FieldFiltersState) => void;
}

export function FieldFilters({ filters, onChange }: Props) {
  return (
    <div className="flex items-center gap-3 flex-wrap">
      <div className="relative flex-1 min-w-[200px] max-w-xs">
        <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
        <input
          type="text"
          placeholder="Search fields..."
          value={filters.search ?? ""}
          onChange={(e) => onChange({ ...filters, search: e.target.value || undefined })}
          className="input pl-8 text-sm h-8 py-0"
        />
      </div>
      <input
        type="text"
        placeholder="District"
        value={filters.district ?? ""}
        onChange={(e) => onChange({ ...filters, district: e.target.value || undefined })}
        className="input w-32 text-sm h-8 py-0"
      />
      <input
        type="text"
        placeholder="Crop"
        value={filters.crop ?? ""}
        onChange={(e) => onChange({ ...filters, crop: e.target.value || undefined })}
        className="input w-28 text-sm h-8 py-0"
      />
      <select
        className="input w-40 text-sm h-8 py-0"
        aria-label="Filter by stress"
        value={filters.stress_class ?? ""}
        onChange={(e) => onChange({ ...filters, stress_class: e.target.value || undefined })}
      >
        <option value="">All Stress Levels</option>
        <option value="HEALTHY">Healthy</option>
        <option value="MILD_STRESS">Mild Stress</option>
        <option value="MODERATE_STRESS">Moderate Stress</option>
        <option value="SEVERE_STRESS">Severe Stress</option>
      </select>
    </div>
  );
}
