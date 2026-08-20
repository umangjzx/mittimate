"use client";

import { Search } from "lucide-react";

export interface UserFiltersState {
  search?: string;
  role?: string;
  is_active?: boolean;
}

interface Props {
  filters: UserFiltersState;
  onChange: (filters: UserFiltersState) => void;
}

const ROLES = ["ADMIN", "AGRONOMIST", "FIELD_OFFICER", "FARMER", "RESEARCHER", "VIEWER"];

export function UserFilters({ filters, onChange }: Props) {
  return (
    <div className="flex items-center gap-3 flex-wrap">
      <div className="relative flex-1 min-w-[200px] max-w-xs">
        <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
        <input
          type="text"
          placeholder="Search name or email..."
          value={filters.search ?? ""}
          onChange={(e) => onChange({ ...filters, search: e.target.value || undefined })}
          className="input pl-8 text-sm h-8 py-0"
        />
      </div>
      <select
        className="input w-40 text-sm h-8 py-0"
        aria-label="Filter by role"
        value={filters.role ?? ""}
        onChange={(e) => onChange({ ...filters, role: e.target.value || undefined })}
      >
        <option value="">All Roles</option>
        {ROLES.map((r) => (
          <option key={r} value={r}>{r}</option>
        ))}
      </select>
      <select
        className="input w-36 text-sm h-8 py-0"
        aria-label="Filter by status"
        value={filters.is_active === undefined ? "" : String(filters.is_active)}
        onChange={(e) =>
          onChange({
            ...filters,
            is_active: e.target.value === "" ? undefined : e.target.value === "true",
          })
        }
      >
        <option value="">All Statuses</option>
        <option value="true">Active</option>
        <option value="false">Inactive</option>
      </select>
    </div>
  );
}
