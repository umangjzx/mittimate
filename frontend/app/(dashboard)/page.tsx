import { Suspense } from "react";
import { OverviewMetrics } from "@/features/analytics/OverviewMetrics";
import { RegionalHealthMap } from "@/features/analytics/RegionalHealthMap";
import { StressTrendsChart } from "@/features/analytics/StressTrendsChart";
import { TopRiskFields } from "@/features/analytics/TopRiskFields";
import { DemoBanner } from "@/components/ui/DemoBanner";
import { MetricSkeleton } from "@/components/ui/Skeletons";

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      {/* Demo mode warning */}
      <DemoBanner />

      {/* Page header */}
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">
          Agricultural Intelligence Overview
        </h1>
        <p className="text-slate-400 text-sm mt-1">
          Satellite-powered crop health monitoring across all monitored fields.
        </p>
      </div>

      {/* KPI tiles */}
      <Suspense fallback={<MetricSkeleton count={5} />}>
        <OverviewMetrics />
      </Suspense>

      {/* Main content grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Map — takes 2/3 */}
        <div className="xl:col-span-2">
          <div className="card h-96">
            <h2 className="section-heading">Regional Health Map</h2>
            <Suspense fallback={<div className="h-72 bg-surface rounded-lg animate-pulse" />}>
              <RegionalHealthMap />
            </Suspense>
          </div>
        </div>

        {/* Top risk fields — 1/3 */}
        <div>
          <div className="card h-96 overflow-y-auto">
            <h2 className="section-heading">High-Risk Fields</h2>
            <Suspense fallback={<div className="space-y-2">{Array(4).fill(0).map((_, i) => <div key={i} className="h-16 bg-surface rounded animate-pulse" />)}</div>}>
              <TopRiskFields />
            </Suspense>
          </div>
        </div>
      </div>

      {/* Stress trend chart */}
      <div className="card">
        <h2 className="section-heading">Stress Trends</h2>
        <Suspense fallback={<div className="h-48 bg-surface rounded animate-pulse" />}>
          <StressTrendsChart />
        </Suspense>
      </div>
    </div>
  );
}
