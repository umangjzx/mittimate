"use client";

import { useMemo, useState } from "react";
import { useDistrictSummary, useDistrictTrends, useDistinctDistricts, useOverviewMetrics, StressDistribution } from "@/services/analyticsService";
import { useFields } from "@/services/fieldService";
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Legend,
  AreaChart, Area,
} from "recharts";
import { MapPin, TrendingDown, TrendingUp, Minus, AlertTriangle, CheckCircle, Droplets, Layers } from "lucide-react";
import { clsx } from "clsx";

const STRESS_BAR_COLOR: Record<string, string> = {
  HEALTHY: "#22c55e",
  MILD_STRESS: "#facc15",
  MODERATE_STRESS: "#f97316",
  SEVERE_STRESS: "#ef4444",
  NO_DATA: "#64748b",
};

const STRESS_COLORS = {
  healthy:         "#22c55e",
  mild_stress:     "#facc15",
  moderate_stress: "#f97316",
  severe_stress:   "#ef4444",
};

const DONUT_COLORS = [
  "#22c55e", "#facc15", "#f97316", "#ef4444",
];

function KPITile({
  label, value, sub, icon: Icon, color,
}: {
  label: string; value: string | number; sub?: string;
  icon?: React.ElementType; color?: string;
}) {
  return (
    <div className="metric-tile">
      <div className="flex items-center justify-between mb-2">
        <span className="metric-label">{label}</span>
        {Icon && (
          <div
            className="w-7 h-7 rounded-lg flex items-center justify-center"
            style={{ backgroundColor: `${color ?? "#64748b"}20` }}
          >
            <Icon size={13} style={{ color: color ?? "#64748b" }} />
          </div>
        )}
      </div>
      <div className="metric-value" style={{ color: color ?? "#f1f5f9" }}>
        {value}
      </div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

function StressDonut({ data }: { data: StressDistribution }) {
  const entries = [
    { name: "Healthy",          value: data.healthy         ?? 0, color: DONUT_COLORS[0] },
    { name: "Mild Stress",      value: data.mild_stress     ?? 0, color: DONUT_COLORS[1] },
    { name: "Moderate Stress",  value: data.moderate_stress ?? 0, color: DONUT_COLORS[2] },
    { name: "Severe Stress",    value: data.severe_stress   ?? 0, color: DONUT_COLORS[3] },
  ].filter(e => e.value > 0);

  if (entries.length === 0) {
    return (
      <div className="h-44 flex items-center justify-center text-slate-500 text-sm">
        No prediction data yet.
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={176}>
      <PieChart>
        <Pie
          data={entries}
          dataKey="value"
          nameKey="name"
          cx="50%"
          cy="50%"
          innerRadius={50}
          outerRadius={78}
          paddingAngle={2}
        >
          {entries.map((e, i) => (
            <Cell key={i} fill={e.color} stroke="transparent" />
          ))}
        </Pie>
        <Tooltip
          contentStyle={{
            backgroundColor: "#1e293b",
            border: "1px solid #334155",
            borderRadius: "8px",
            fontSize: "12px",
            color: "#f1f5f9",
          }}
        />
        <Legend
          iconType="circle"
          iconSize={8}
          wrapperStyle={{ fontSize: "11px", color: "#94a3b8" }}
        />
      </PieChart>
    </ResponsiveContainer>
  );
}

function TrendsChart({ data }: { data: any[] }) {
  if (!data?.length) {
    return (
      <div className="h-44 flex items-center justify-center text-slate-500 text-sm">
        Trend data available after pipeline runs for multiple weeks.
      </div>
    );
  }
  return (
    <ResponsiveContainer width="100%" height={176}>
      <AreaChart data={data} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
        <XAxis dataKey="week" tick={{ fill: "#94a3b8", fontSize: 10 }} />
        <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1e293b",
            border: "1px solid #334155",
            borderRadius: "8px",
            fontSize: "11px",
            color: "#f1f5f9",
          }}
        />
        <Area type="monotone" dataKey="healthy"         stackId="1" stroke="#22c55e" fill="#22c55e40" />
        <Area type="monotone" dataKey="mild_stress"     stackId="1" stroke="#facc15" fill="#facc1540" />
        <Area type="monotone" dataKey="moderate_stress" stackId="1" stroke="#f97316" fill="#f9731640" />
        <Area type="monotone" dataKey="severe_stress"   stackId="1" stroke="#ef4444" fill="#ef444440" />
      </AreaChart>
    </ResponsiveContainer>
  );
}

function FieldComparisonChart({ fields }: { fields: any[] }) {
  const data = [...fields]
    .filter(f => f.latest_health_score !== null && f.latest_health_score !== undefined)
    .sort((a, b) => (a.latest_health_score ?? 0) - (b.latest_health_score ?? 0))
    .map(f => ({
      name: f.field_name.length > 20 ? f.field_name.slice(0, 19).trimEnd() + "…" : f.field_name,
      score: f.latest_health_score,
      stress: f.latest_stress_class ?? "NO_DATA",
    }));

  if (data.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center text-slate-500 text-sm">
        No field health scores yet. Run analysis on fields to populate this chart.
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={Math.max(220, data.length * 34)}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#334155" horizontal={false} />
        <XAxis type="number" domain={[0, 100]} tick={{ fill: "#94a3b8", fontSize: 10 }} />
        <YAxis type="category" dataKey="name" width={140} tick={{ fill: "#cbd5e1", fontSize: 11 }} />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1e293b", border: "1px solid #334155",
            borderRadius: "8px", fontSize: "12px", color: "#f1f5f9",
          }}
          formatter={(value: any, _name: any, props: any) => [
            `${value}/100`, props.payload.stress.replace(/_/g, " "),
          ]}
        />
        <Bar dataKey="score" radius={[0, 4, 4, 0]}>
          {data.map((d, i) => (
            <Cell key={i} fill={STRESS_BAR_COLOR[d.stress] ?? "#64748b"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function CropDistributionChart({ fields }: { fields: any[] }) {
  const counts: Record<string, number> = {};
  fields.forEach(f => {
    if (f.crop) counts[f.crop] = (counts[f.crop] ?? 0) + 1;
  });
  const data = Object.entries(counts)
    .map(([crop, count]) => ({ crop, count }))
    .sort((a, b) => b.count - a.count);

  if (data.length === 0) {
    return (
      <div className="h-44 flex items-center justify-center text-slate-500 text-sm">
        No crops assigned yet.
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={176}>
      <BarChart data={data} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
        <XAxis dataKey="crop" tick={{ fill: "#94a3b8", fontSize: 10 }} />
        <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} allowDecimals={false} />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1e293b", border: "1px solid #334155",
            borderRadius: "8px", fontSize: "12px", color: "#f1f5f9",
          }}
        />
        <Bar dataKey="count" fill="#4ade80" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export default function AnalyticsPage() {
  const [selectedDistrict, setSelectedDistrict] = useState<string>("");
  const { data: districts = [], isLoading: loadingDistricts } = useDistinctDistricts();
  const { data: summary, isLoading: loadingSummary } = useDistrictSummary(
    selectedDistrict || null
  );
  const { data: trends } = useDistrictTrends(selectedDistrict || null, 8);
  const { data: overview, isLoading: loadingOverview } = useOverviewMetrics();
  const { data: fieldsData, isLoading: loadingFields } = useFields({ page_size: 100 });
  const allFields = useMemo(() => fieldsData?.items ?? [], [fieldsData]);

  const dist = summary?.stress_distribution;
  const total = summary?.total_fields ?? 0;
  const atRisk = (dist?.moderate_stress ?? 0) + (dist?.severe_stress ?? 0);
  const atRiskPct = total > 0 ? Math.round((atRisk / total) * 100) : 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Analytics</h1>
        <p className="text-slate-400 text-sm mt-1">
          Platform-wide crop health metrics, field comparisons, and district-level trends.
        </p>
      </div>

      {/* Platform-wide overview — always visible, no district needed */}
      {loadingOverview ? (
        <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-4">
          {Array(6).fill(0).map((_, i) => (
            <div key={i} className="card h-20 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
          <KPITile label="Total Fields" value={overview?.total_fields ?? "—"} icon={Layers} color="#94a3b8" />
          <KPITile label="Avg Health Score" value={overview?.avg_health_score ?? "—"} icon={TrendingUp}
            color={(overview?.avg_health_score ?? 0) >= 60 ? "#22c55e" : "#f97316"} sub="/100" />
          <KPITile label="Healthy" value={overview?.healthy ?? "—"} icon={CheckCircle} color="#22c55e" />
          <KPITile label="At Risk" value={overview?.at_risk ?? "—"} icon={AlertTriangle} color="#f97316" />
          <KPITile label="Water Stress" value={overview?.water_stress_pct != null ? `${overview.water_stress_pct}%` : "—"} icon={Droplets} color="#3b82f6" />
          <KPITile label="No Data" value={overview?.no_data ?? "—"} icon={Minus} color="#64748b" />
        </div>
      )}

      {/* Field comparison + crop distribution — real cross-field data, no district filter needed */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <div className="card">
          <h2 className="section-heading">Field Health Comparison</h2>
          {loadingFields ? (
            <div className="h-64 bg-surface rounded animate-pulse" />
          ) : (
            <FieldComparisonChart fields={allFields} />
          )}
        </div>
        <div className="card">
          <h2 className="section-heading">Crop Distribution</h2>
          {loadingFields ? (
            <div className="h-44 bg-surface rounded animate-pulse" />
          ) : (
            <CropDistributionChart fields={allFields} />
          )}
        </div>
      </div>

      {/* District drill-down */}
      <div className="flex items-center justify-between flex-wrap gap-3 pt-2 border-t border-surface-border">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">District Drill-Down</h2>
          <p className="text-slate-500 text-xs mt-0.5">
            Select a district to see its stress distribution and weekly trend.
          </p>
        </div>

        {/* District selector */}
        <div className="flex items-center gap-2">
          <MapPin size={14} className="text-slate-500" />
          <select
            value={selectedDistrict}
            onChange={e => setSelectedDistrict(e.target.value)}
            className="input w-48 text-sm h-9 py-0"
            aria-label="Select district"
          >
            <option value="">Choose a district…</option>
            {districts.map(d => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
        </div>
      </div>

      {/* KPI tiles */}
      {loadingSummary ? (
        <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-5 gap-4">
          {Array(5).fill(0).map((_, i) => (
            <div key={i} className="card h-20 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-4">
          <KPITile label="Total Fields" value={summary?.total_fields ?? "—"} color="#94a3b8" />
          <KPITile
            label="Healthy"
            value={dist?.healthy ?? "—"}
            icon={CheckCircle}
            color="#22c55e"
            sub={total > 0 ? `${Math.round(((dist?.healthy ?? 0) / total) * 100)}%` : undefined}
          />
          <KPITile
            label="Mild Stress"
            value={dist?.mild_stress ?? "—"}
            color="#facc15"
            sub={total > 0 ? `${Math.round(((dist?.mild_stress ?? 0) / total) * 100)}%` : undefined}
          />
          <KPITile
            label="At Risk"
            value={atRisk || "—"}
            icon={AlertTriangle}
            color="#f97316"
            sub={total > 0 ? `${atRiskPct}% of fields` : undefined}
          />
          <KPITile
            label="Severe"
            value={dist?.severe_stress ?? "—"}
            color="#ef4444"
          />
        </div>
      )}

      {/* Charts row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Stress distribution donut */}
        <div className="card">
          <h2 className="section-heading">Stress Distribution</h2>
          {dist ? (
            <StressDonut data={dist} />
          ) : (
            <div className="h-44 flex items-center justify-center text-slate-500 text-sm">
              {selectedDistrict ? "No data available." : "Select a district above."}
            </div>
          )}
        </div>

        {/* Weekly stress trend */}
        <div className="card">
          <h2 className="section-heading">Weekly Stress Trend</h2>
          <TrendsChart data={trends?.data ?? []} />
          {trends?.note && (
            <p className="text-[11px] text-slate-600 mt-2">{trends.note}</p>
          )}
        </div>
      </div>

      {/* No district selected hint */}
      {!selectedDistrict && !loadingDistricts && (
        <div className="card text-slate-500 text-sm text-center py-6">
          Select a district from the dropdown above to view detailed analytics.
          {districts.length === 0 && (
            <p className="text-xs text-slate-600 mt-2">
              No fields with district assignments found.
              Add fields with district data to populate this view.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
