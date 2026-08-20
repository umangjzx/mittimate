"use client";

export type Filters = {
  district?: string;
  crop?: string;
  stressClass?: string;
};

interface Props {
  filters: Filters;
  onChange: (filters: Filters) => void;
}

export function MapFilters({ filters, onChange }: Props) {
  return (
    <div className="flex items-center gap-2">
      <input
        type="text"
        placeholder="District..."
        value={filters.district ?? ""}
        onChange={(e) => onChange({ ...filters, district: e.target.value })}
        className="input w-32 py-1.5 text-xs h-8"
      />
      <input
        type="text"
        placeholder="Crop..."
        value={filters.crop ?? ""}
        onChange={(e) => onChange({ ...filters, crop: e.target.value })}
        className="input w-28 py-1.5 text-xs h-8"
      />
      <select
        value={filters.stressClass ?? ""}
        onChange={(e) => onChange({ ...filters, stressClass: e.target.value })}
        className="input w-36 py-1.5 text-xs h-8"
        aria-label="Filter by stress class"
      >
        <option value="">All Stress Levels</option>
        <option value="HEALTHY">Healthy</option>
        <option value="MILD_STRESS">Mild Stress</option>
        <option value="MODERATE_STRESS">Moderate Stress</option>
        <option value="SEVERE_STRESS">Severe Stress</option>
        <option value="NO_DATA">No Data</option>
      </select>
    </div>
  );
}
