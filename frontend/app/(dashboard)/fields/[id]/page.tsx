import { Suspense } from "react";
import { FieldHealthHeader } from "@/features/health/FieldHealthHeader";
import { SatelliteTimeSeries } from "@/features/health/SatelliteTimeSeries";
import { StressExplanationCard } from "@/features/health/StressExplanationCard";
import { RecommendationPanel } from "@/features/recommendations/RecommendationPanel";
import { StressTimeline } from "@/features/health/StressTimeline";
import { EnvironmentPanel } from "@/features/health/EnvironmentPanel";
import { AIInsightCard } from "@/features/health/AIInsightCard";
import { SatelliteImageCard } from "@/features/health/SatelliteImageCard";

interface Props {
  params: { id: string };
}

export default function FieldDetailPage({ params }: Props) {
  const fieldId = params.id;

  return (
    <div className="space-y-6">
      {/* Field summary header */}
      <Suspense fallback={<div className="card h-28 animate-pulse" />}>
        <FieldHealthHeader fieldId={fieldId} />
      </Suspense>

      {/* Two-column layout */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Left column — satellite data */}
        <div className="xl:col-span-2 space-y-6">
          <div className="card">
            <h2 className="section-heading">Satellite Index Time Series</h2>
            <Suspense fallback={<div className="h-64 bg-surface rounded animate-pulse" />}>
              <SatelliteTimeSeries fieldId={fieldId} />
            </Suspense>
          </div>

          <div className="card">
            <h2 className="section-heading">Stress Timeline</h2>
            <Suspense fallback={<div className="h-32 bg-surface rounded animate-pulse" />}>
              <StressTimeline fieldId={fieldId} />
            </Suspense>
          </div>

          <div className="card">
            <h2 className="section-heading">Satellite Imagery</h2>
            <SatelliteImageCard fieldId={fieldId} />
          </div>
        </div>

        {/* Right column — analysis and recommendations */}
        <div className="space-y-6">
          <div className="card">
            <h2 className="section-heading">Stress Analysis</h2>
            <Suspense fallback={<div className="h-48 bg-surface rounded animate-pulse" />}>
              <StressExplanationCard fieldId={fieldId} />
            </Suspense>
            <div className="mt-4 pt-4 border-t border-surface-border">
              <AIInsightCard fieldId={fieldId} />
            </div>
          </div>

          <div className="card">
            <h2 className="section-heading">Environment & Data Source</h2>
            <Suspense fallback={<div className="h-40 bg-surface rounded animate-pulse" />}>
              <EnvironmentPanel fieldId={fieldId} />
            </Suspense>
          </div>

          <div className="card">
            <h2 className="section-heading">Intercropping Recommendations</h2>
            <Suspense fallback={<div className="h-48 bg-surface rounded animate-pulse" />}>
              <RecommendationPanel fieldId={fieldId} />
            </Suspense>
          </div>
        </div>
      </div>
    </div>
  );
}
