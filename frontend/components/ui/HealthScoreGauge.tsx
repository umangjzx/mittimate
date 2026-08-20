"use client";

interface Props {
  score: number;
  size?: number;
}

const CATEGORY_CONFIG = [
  { min: 80, label: "Excellent", color: "#22c55e" },
  { min: 65, label: "Good",      color: "#86efac" },
  { min: 50, label: "Watch",     color: "#facc15" },
  { min: 30, label: "At Risk",   color: "#f97316" },
  { min: 0,  label: "Critical",  color: "#ef4444" },
];

function getCategory(score: number) {
  return CATEGORY_CONFIG.find((c) => score >= c.min) ?? CATEGORY_CONFIG[CATEGORY_CONFIG.length - 1];
}

export function HealthScoreGauge({ score, size = 80 }: Props) {
  const cat = getCategory(score);
  const radius = (size - 8) / 2;
  const circumference = 2 * Math.PI * radius;
  // Only show top 180 degrees (semicircle gauge)
  const arc = circumference * 0.75;
  const offset = arc - (score / 100) * arc;

  return (
    <div className="flex flex-col items-center gap-1">
      <svg width={size} height={size * 0.65} viewBox={`0 0 ${size} ${size}`}>
        {/* Background arc */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#334155"
          strokeWidth={6}
          strokeDasharray={`${arc} ${circumference}`}
          strokeDashoffset={0}
          strokeLinecap="round"
          transform={`rotate(135 ${size / 2} ${size / 2})`}
        />
        {/* Score arc */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={cat.color}
          strokeWidth={6}
          strokeDasharray={`${arc} ${circumference}`}
          strokeDashoffset={offset}
          strokeLinecap="round"
          transform={`rotate(135 ${size / 2} ${size / 2})`}
          style={{ transition: "stroke-dashoffset 0.8s ease" }}
        />
        {/* Score text */}
        <text
          x={size / 2}
          y={size / 2 + 4}
          textAnchor="middle"
          fill={cat.color}
          fontSize={size * 0.22}
          fontWeight="600"
          fontFamily="Inter, sans-serif"
        >
          {Math.round(score)}
        </text>
      </svg>
      <span className="text-xs font-medium" style={{ color: cat.color }}>
        {cat.label}
      </span>
    </div>
  );
}
