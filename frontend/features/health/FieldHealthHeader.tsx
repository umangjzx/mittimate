"use client";

import { useField, useFieldHealth, useAnalyzeField, useJobStatus } from "@/services/fieldService";
import { HealthScoreGauge } from "@/components/ui/HealthScoreGauge";
import { StressBadge } from "@/components/ui/StressBadge";
import { JobPoller } from "@/components/ui/JobPoller";
import { SatelliteDataFreshness } from "@/features/health/SatelliteDataFreshness";
import { FlaskConical, MapPin, Sprout, Calendar, Play, Loader2 } from "lucide-react";
import { format } from "date-fns";
import { useState } from "react";
import { toast } from "react-toastify";
import { useQueryClient } from "@tanstack/react-query";

interface Props {
  fieldId: string;
}

export function FieldHealthHeader({ fieldId }: Props) {
  const { data: field } = useField(fieldId);
  const { data: health } = useFieldHealth(fieldId);
  const analyzeMutation = useAnalyzeField();
  const [jobId, setJobId] = useState<string | null>(null);
  const { data: job } = useJobStatus(jobId);
  const qc = useQueryClient();

  const handleJobSettled = (status: "COMPLETED" | "FAILED") => {
    if (status === "COMPLETED") {
      qc.invalidateQueries({ queryKey: ["field-health", fieldId] });
      qc.invalidateQueries({ queryKey: ["timeseries", fieldId] });
      qc.invalidateQueries({ queryKey: ["recommendations", fieldId] });
      qc.invalidateQueries({ queryKey: ["stress-timeline", fieldId] });
      toast.success("Analysis complete.");
    } else {
      toast.error("Analysis failed. Check job details for more information.");
    }
    setJobId(null);
  };

  const handleAnalyze = async () => {
    try {
      const result = await analyzeMutation.mutateAsync({ fieldId });
      setJobId(result.job_id);
      toast.info("Analysis started. Processing satellite data...");
    } catch {
      toast.error("Failed to start analysis.");
    }
  };

  const isProcessing =
    analyzeMutation.isPending ||
    job?.status === "QUEUED" ||
    job?.status === "RUNNING";

  if (!field) return null;

  return (
    <div className="card">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        {/* Field info */}
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold text-slate-100">{field.field_name}</h1>
            {field.is_demo && (
              <span className="flex items-center gap-1 text-[10px] bg-yellow-900/30 text-yellow-400 border border-yellow-700/50 px-2 py-0.5 rounded-full">
                <FlaskConical size={9} />
                Demo
              </span>
            )}
            <SatelliteDataFreshness fieldId={fieldId} />
          </div>

          <div className="flex items-center gap-4 text-sm text-slate-400 flex-wrap">
            <span className="flex items-center gap-1.5">
              <Sprout size={13} className="text-brand-500" />
              {field.crop ?? "Crop not set"}
            </span>
            <span className="flex items-center gap-1.5">
              <MapPin size={13} />
              {field.district ?? "—"}{field.state ? `, ${field.state}` : ""}
            </span>
            {field.area_ha && (
              <span>{field.area_ha} ha</span>
            )}
            {field.sowing_date && (
              <span className="flex items-center gap-1.5">
                <Calendar size={13} />
                Sown {format(new Date(field.sowing_date), "dd MMM yyyy")}
              </span>
            )}
          </div>
        </div>

        {/* Health summary */}
        <div className="flex items-center gap-6">
          {health?.health_score != null && (
            <HealthScoreGauge score={health.health_score} size={72} />
          )}

          <div className="space-y-1.5">
            {health?.stress_class && (
              <StressBadge stressClass={health.stress_class} />
            )}
            {health?.stress_driver && health.stress_driver !== "NONE" && (
              <div className="text-xs text-slate-400">
                Driver: <span className="text-slate-200">
                  {health.stress_driver.replace(/_/g, " ")}
                </span>
              </div>
            )}
            {health?.confidence && (
              <div className="text-xs text-slate-500">
                Confidence: {Math.round(health.confidence * 100)}%
              </div>
            )}
          </div>

          {/* Analyze button */}
          <button
            onClick={handleAnalyze}
            disabled={isProcessing}
            className="btn-primary flex items-center gap-2 text-sm"
          >
            {isProcessing ? (
              <>
                <Loader2 size={13} className="animate-spin" />
                Processing...
              </>
            ) : (
              <>
                <Play size={13} />
                Analyze
              </>
            )}
          </button>
        </div>
      </div>

      {/* Job progress */}
      {jobId && (
        <div className="mt-4">
          <JobPoller jobId={jobId} onSettled={handleJobSettled} />
        </div>
      )}

      {/* No data state */}
      {!health && (
        <div className="mt-4 p-3 bg-surface rounded-lg text-sm text-slate-500 border border-surface-border">
          No analysis available yet. Click <strong className="text-slate-300">Analyze</strong> to run
          satellite processing and stress detection for this field.
        </div>
      )}
    </div>
  );
}
