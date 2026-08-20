const LEGEND_ITEMS = [
  { color: "#22c55e", label: "Healthy" },
  { color: "#facc15", label: "Mild Stress" },
  { color: "#f97316", label: "Moderate Stress" },
  { color: "#ef4444", label: "Severe Stress" },
  { color: "#94a3b8", label: "No Data" },
];

export function MapLegend() {
  return (
    <div className="absolute bottom-4 left-4 z-[1000] card py-3 px-4 text-xs space-y-1.5">
      <div className="text-slate-400 font-medium uppercase tracking-wider text-[10px] mb-2">
        Crop Stress
      </div>
      {LEGEND_ITEMS.map(({ color, label }) => (
        <div key={label} className="flex items-center gap-2">
          <div
            className="w-3 h-3 rounded-sm flex-shrink-0"
            style={{ backgroundColor: color }}
          />
          <span className="text-slate-300">{label}</span>
        </div>
      ))}
    </div>
  );
}
