import { NewFieldForm } from "@/features/fields/NewFieldForm";

export const metadata = {
  title: "Add Field — Crop Health Platform",
};

export default function NewFieldPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Add Field</h1>
        <p className="text-slate-400 text-sm mt-1">
          Register a new field for satellite monitoring and analysis.
        </p>
      </div>
      <NewFieldForm />
    </div>
  );
}
