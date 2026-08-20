"use client";

import { useMemo, useState } from "react";
import { useFields } from "@/services/fieldService";
import { apiClient } from "@/services/api";
import { FileText, Download, Loader2, FileJson, FileSpreadsheet, MapPin, FileType } from "lucide-react";

type Format = "pdf" | "html" | "json" | "csv" | "geojson";

const FORMATS: { value: Format; label: string; icon: React.ElementType; desc: string; action: "download" | "preview" }[] = [
  { value: "pdf", label: "PDF", icon: FileText, desc: "Full 7-section field report — summary, health, evidence, observations, recommendations, provenance, disclaimer.", action: "download" },
  { value: "html", label: "HTML", icon: FileType, desc: "Same report, styled for the browser.", action: "preview" },
  { value: "json", label: "JSON", icon: FileJson, desc: "Complete structured data — for integration or inspection.", action: "download" },
  { value: "csv", label: "CSV", icon: FileSpreadsheet, desc: "Satellite observation history as a spreadsheet.", action: "download" },
  { value: "geojson", label: "GeoJSON", icon: MapPin, desc: "Field boundary geometry + latest health properties.", action: "download" },
];

async function downloadReport(fieldId: string, fieldName: string, format: Format, action: "download" | "preview") {
  const res = await apiClient.get(`/fields/${fieldId}/report`, {
    params: { format },
    responseType: "blob",
  });

  const blob = new Blob([res.data], { type: res.headers["content-type"] });
  const url = URL.createObjectURL(blob);

  if (action === "preview") {
    window.open(url, "_blank");
    setTimeout(() => URL.revokeObjectURL(url), 30_000);
    return;
  }

  const ext = format === "geojson" ? "geojson" : format;
  const safeName = fieldName.replace(/[^a-z0-9]+/gi, "_").toLowerCase();
  const a = document.createElement("a");
  a.href = url;
  a.download = `${safeName}_report.${ext}`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export default function ReportsPage() {
  const { data: fieldsData, isLoading } = useFields({ page_size: 100 });
  const fields = useMemo(() => fieldsData?.items ?? [], [fieldsData]);

  const [selectedFieldId, setSelectedFieldId] = useState<string>("");
  const [pending, setPending] = useState<Format | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [bulkPending, setBulkPending] = useState(false);

  const selectedField = fields.find((f) => f.id === selectedFieldId);

  async function handleGenerate(format: Format, action: "download" | "preview") {
    if (!selectedField) return;
    setPending(format);
    setError(null);
    try {
      await downloadReport(selectedField.id, selectedField.field_name, format, action);
    } catch (e: any) {
      setError(e?.response?.data?.message || e?.message || "Report generation failed.");
    } finally {
      setPending(null);
    }
  }

  async function handleBulkCsv() {
    setBulkPending(true);
    setError(null);
    try {
      for (const f of fields) {
        await downloadReport(f.id, f.field_name, "csv", "download");
      }
    } catch (e: any) {
      setError(e?.response?.data?.message || e?.message || "Bulk export failed.");
    } finally {
      setBulkPending(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Reports</h1>
        <p className="text-slate-400 text-sm mt-1">
          Generate detailed field reports — health assessment, satellite evidence, recommendations,
          and model provenance — in multiple formats.
        </p>
      </div>

      <div className="card space-y-4">
        <div>
          <label className="text-xs uppercase tracking-wide text-slate-500 mb-1.5 block">
            Select Field
          </label>
          {isLoading ? (
            <div className="h-9 bg-surface rounded animate-pulse w-full max-w-md" />
          ) : (
            <select
              value={selectedFieldId}
              onChange={(e) => setSelectedFieldId(e.target.value)}
              className="input w-full max-w-md text-sm h-9 py-0"
            >
              <option value="">Choose a field…</option>
              {fields.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.field_name} — {f.crop ?? "no crop"} {f.district ? `(${f.district})` : ""}
                </option>
              ))}
            </select>
          )}
        </div>

        {selectedField && (
          <div className="flex items-center gap-4 text-xs text-slate-500 border-t border-surface-border pt-3">
            <span>Crop: <span className="text-slate-300">{selectedField.crop ?? "—"}</span></span>
            <span>Health Score: <span className="text-slate-300">{selectedField.latest_health_score ?? "—"}</span></span>
            <span>Status: <span className="text-slate-300">{selectedField.latest_stress_class?.replace(/_/g, " ") ?? "No data"}</span></span>
          </div>
        )}

        {error && (
          <div className="text-xs text-red-400 bg-red-900/20 border border-red-800/40 rounded-lg px-3 py-2">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-3">
          {FORMATS.map((fmt) => (
            <button
              key={fmt.value}
              disabled={!selectedField || pending !== null}
              onClick={() => handleGenerate(fmt.value, fmt.action)}
              className="text-left p-3 rounded-lg border border-surface-border bg-surface hover:border-brand-700/50 hover:bg-brand-900/10 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <div className="flex items-center justify-between mb-1.5">
                <fmt.icon size={15} className="text-brand-400" />
                {pending === fmt.value ? (
                  <Loader2 size={13} className="text-slate-500 animate-spin" />
                ) : (
                  <Download size={13} className="text-slate-600" />
                )}
              </div>
              <div className="text-sm font-medium text-slate-200">{fmt.label}</div>
              <div className="text-[11px] text-slate-500 mt-1 leading-snug">{fmt.desc}</div>
            </button>
          ))}
        </div>
      </div>

      <div className="card">
        <h2 className="section-heading">Bulk Export</h2>
        <p className="text-slate-400 text-sm mb-3">
          Download satellite observation history (CSV) for every monitored field, one file per field.
        </p>
        <button
          onClick={handleBulkCsv}
          disabled={bulkPending || fields.length === 0}
          className="btn-secondary text-sm flex items-center gap-2 disabled:opacity-50"
        >
          {bulkPending ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />}
          Export All Fields ({fields.length})
        </button>
      </div>
    </div>
  );
}
