import { Suspense } from "react";
import { TableSkeleton } from "@/components/ui/Skeletons";
import { FieldList } from "@/features/fields/FieldList";

export const metadata = { title: "Crop Health — Crop Health Platform" };

export default function CropHealthPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Crop Health</h1>
        <p className="text-slate-400 text-sm mt-1">
          Health scores and stress classifications for all monitored fields.
        </p>
      </div>
      <Suspense fallback={<TableSkeleton rows={8} />}>
        <FieldList />
      </Suspense>
    </div>
  );
}
