"use client";

import { useJobStatus } from "@/services/fieldService";
import { Loader2, CheckCircle2, XCircle } from "lucide-react";
import { useEffect, useRef } from "react";

interface Props {
  jobId: string | null;
  /** Called once when the job reaches COMPLETED or FAILED. */
  onSettled?: (status: "COMPLETED" | "FAILED") => void;
  compact?: boolean;
}

/**
 * Polls /api/v1/jobs/{id} every 2s (via useJobStatus) and renders the
 * current pipeline step. Stops polling itself once the job settles.
 */
export function JobPoller({ jobId, onSettled, compact = false }: Props) {
  const { data: job } = useJobStatus(jobId);
  const settledFor = useRef<string | null>(null);

  const isRunning = job?.status === "QUEUED" || job?.status === "RUNNING";
  const isDone = job?.status === "COMPLETED";
  const isFailed = job?.status === "FAILED" || job?.status === "CANCELLED";

  useEffect(() => {
    if (!jobId || !job) return;
    if ((isDone || isFailed) && settledFor.current !== jobId) {
      settledFor.current = jobId;
      onSettled?.(isDone ? "COMPLETED" : "FAILED");
    }
  }, [jobId, job, isDone, isFailed, onSettled]);

  if (!jobId || !job) return null;

  const steps: string[] = Array.isArray(job.step_messages) ? job.step_messages : [];

  if (compact) {
    return (
      <div className="flex items-center gap-2 text-xs text-slate-400">
        {isRunning && <Loader2 size={12} className="animate-spin text-brand-500" />}
        {isDone && <CheckCircle2 size={12} className="text-green-400" />}
        {isFailed && <XCircle size={12} className="text-red-400" />}
        <span>{job.current_step ?? job.status}</span>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-surface-border bg-surface p-3 space-y-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm">
          {isRunning && <Loader2 size={14} className="animate-spin text-brand-500" />}
          {isDone && <CheckCircle2 size={14} className="text-green-400" />}
          {isFailed && <XCircle size={14} className="text-red-400" />}
          <span className="text-slate-200">{job.current_step ?? job.status}</span>
        </div>
        <span className="text-xs text-slate-500">{job.progress_pct ?? 0}%</span>
      </div>

      <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${
            isFailed ? "bg-red-500" : isDone ? "bg-green-500" : "bg-brand-500"
          }`}
          style={{ width: `${Math.min(100, Math.max(0, job.progress_pct ?? 0))}%` }}
        />
      </div>

      {job.error_message && (
        <p className="text-xs text-red-400">{job.error_message}</p>
      )}

      {steps.length > 0 && (
        <ul className="text-xs text-slate-500 space-y-0.5 pt-1">
          {steps.slice(-5).map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
