"use client";

import dynamic from "next/dynamic";

const FieldMap = dynamic(() => import("@/components/map/FieldMap"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-72 bg-surface flex items-center justify-center text-slate-500 text-sm rounded-lg">
      Loading map...
    </div>
  ),
});

export function RegionalHealthMap() {
  return (
    <div className="h-72 rounded-lg overflow-hidden">
      <FieldMap filters={{}} />
    </div>
  );
}
