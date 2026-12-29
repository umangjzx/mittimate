"use client";

import { useEffect, useState } from "react";
import { useFarmers, type FarmerOption } from "@/services/fieldService";
import { extractErrorMessage } from "@/lib/apiError";

interface Props {
  value: FarmerOption | null;
  onChange: (farmer: FarmerOption | null) => void;
}

const describe = (f: FarmerOption) => [f.email, f.district].filter(Boolean).join(" · ");

export function FarmerPicker({ value, onChange }: Props) {
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");

  // Wait for a pause in typing before asking the server
  useEffect(() => {
    const timer = setTimeout(() => setSearch(text.trim()), 300);
    return () => clearTimeout(timer);
  }, [text]);

  const { data, isLoading, isError, error } = useFarmers(search);

  if (value) {
    return (
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm text-slate-200 truncate">{value.name}</p>
          <p className="text-xs text-slate-500 truncate">{describe(value)}</p>
        </div>
        <button
          type="button"
          onClick={() => onChange(null)}
          className="text-xs text-brand-400 hover:text-brand-300 flex-shrink-0"
        >
          Change
        </button>
      </div>
    );
  }

  const farmers = data?.items ?? [];

  return (
    <div className="space-y-2">
      <label htmlFor="farmer-search" className="text-xs text-slate-500 block">
        Search by name or email, then choose who this field belongs to
      </label>
      <input
        id="farmer-search"
        type="search"
        autoComplete="off"
        value={text}
        onChange={(e) => setText(e.target.value)}
        // Enter here should not submit the whole form
        onKeyDown={(e) => e.key === "Enter" && e.preventDefault()}
        className="input text-sm w-full"
      />
      {isLoading ? (
        <p className="text-xs text-slate-500">Loading farmers...</p>
      ) : isError ? (
        <p className="text-xs text-red-400">{extractErrorMessage(error, "Could not load farmers.")}</p>
      ) : farmers.length === 0 ? (
        <p className="text-xs text-slate-500">
          {search ? "No farmers match that search." : "No farmers have signed up yet."}
        </p>
      ) : (
        <>
          <ul className="max-h-48 overflow-y-auto rounded-lg border border-surface-border divide-y divide-surface-border">
            {farmers.map((f) => (
              <li key={f.farmer_id}>
                <button
                  type="button"
                  onClick={() => onChange(f)}
                  className="w-full text-left px-3 py-2 hover:bg-surface"
                >
                  <span className="block text-sm text-slate-200 truncate">{f.name}</span>
                  <span className="block text-xs text-slate-500 truncate">{describe(f)}</span>
                </button>
              </li>
            ))}
          </ul>
          {data && data.total > farmers.length && (
            <p className="text-xs text-slate-500">
              Showing {farmers.length} of {data.total}. Search to narrow the list.
            </p>
          )}
        </>
      )}
    </div>
  );
}
