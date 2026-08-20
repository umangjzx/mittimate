"use client";

import { useFieldHealth } from "@/services/fieldService";
import { differenceInCalendarDays } from "date-fns";
import { Satellite } from "lucide-react";
import { clsx } from "clsx";

interface Props {
  fieldId: string;
}

/** Staleness thresholds, in days since the last satellite observation. */
const FRESH_MAX_DAYS = 5;
const WATCH_MAX_DAYS = 10;

function freshnessConfig(days: number | null) {
  if (days === null) {
    return { label: "No data", className: "bg-slate-800/50 text-slate-400 border-slate-700/50" };
  }
  if (days <= FRESH_MAX_DAYS) {
    return { label: `Last observed ${days === 0 ? "today" : `${days}d ago`}`, className: "bg-green-900/40 text-green-300 border-green-700/50" };
  }
  if (days <= WATCH_MAX_DAYS) {
    return { label: `Last observed ${days}d ago`, className: "bg-yellow-900/40 text-yellow-300 border-yellow-700/50" };
  }
  return { label: `Last observed ${days}d ago`, className: "bg-red-900/40 text-red-300 border-red-700/50" };
}

export function SatelliteDataFreshness({ fieldId }: Props) {
  const { data: health } = useFieldHealth(fieldId);

  const days = health?.latest_observation_date
    ? differenceInCalendarDays(new Date(), new Date(health.latest_observation_date))
    : null;

  const config = freshnessConfig(days);

  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border",
        config.className
      )}
      title={health?.latest_observation_date ? `Observation date: ${health.latest_observation_date}` : undefined}
    >
      <Satellite size={12} />
      {config.label}
    </span>
  );
}
