import { clsx } from "clsx";

const STRESS_CONFIG: Record<string, { label: string; className: string }> = {
  HEALTHY:         { label: "Healthy",        className: "stress-healthy" },
  MILD_STRESS:     { label: "Mild Stress",    className: "stress-mild" },
  MODERATE_STRESS: { label: "Moderate Stress",className: "stress-moderate" },
  SEVERE_STRESS:   { label: "Severe Stress",  className: "stress-severe" },
  NO_DATA:         { label: "No Data",        className: "stress-nodata" },
};

interface Props {
  stressClass: string;
  size?: "sm" | "md";
}

export function StressBadge({ stressClass, size = "md" }: Props) {
  const config = STRESS_CONFIG[stressClass] ?? STRESS_CONFIG["NO_DATA"];
  return (
    <span
      className={clsx(
        "stress-badge",
        config.className,
        size === "sm" && "text-[10px] px-2 py-0.5"
      )}
    >
      {config.label}
    </span>
  );
}
