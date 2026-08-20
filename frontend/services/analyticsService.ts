/**
 * Analytics service — district summary, heatmap, trends, overview metrics.
 */
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "./api";

// ---- Types ----

export interface StressDistribution {
  healthy: number;
  mild_stress: number;
  moderate_stress: number;
  severe_stress: number;
}

export interface DistrictSummary {
  district: string;
  state?: string;
  total_fields: number;
  healthy_fields: number;
  at_risk_pct: number;
  avg_health_score?: number;
  stress_distribution: StressDistribution;
  crop_distribution?: Record<string, number>;
}

export interface TrendPoint {
  week: string;
  healthy: number;
  mild_stress: number;
  moderate_stress: number;
  severe_stress: number;
}

export interface DistrictTrends {
  district: string;
  weeks: number;
  data: TrendPoint[];
  note?: string;
}

export interface OverviewMetrics {
  total_fields: number;
  healthy: number;
  mild_stress: number;
  at_risk: number;   // moderate + severe
  critical: number;  // severe only
  avg_health_score?: number;
  water_stress_pct?: number;
  nutrient_stress_pct?: number;
  no_data: number;
}

// ---- Queries ----

export function useDistrictSummary(district: string | null, state?: string) {
  return useQuery({
    queryKey: ["district-summary", district, state],
    queryFn: async () => {
      const res = await apiClient.get<DistrictSummary>(
        `/districts/${encodeURIComponent(district!)}/summary`,
        { params: state ? { state } : {} }
      );
      return res.data;
    },
    enabled: !!district,
  });
}

export function useDistrictTrends(district: string | null, weeks = 8) {
  return useQuery({
    queryKey: ["district-trends", district, weeks],
    queryFn: async () => {
      const res = await apiClient.get<DistrictTrends>(
        `/districts/${encodeURIComponent(district!)}/trends`,
        { params: { weeks } }
      );
      return res.data;
    },
    enabled: !!district,
  });
}

export function useDistinctDistricts() {
  return useQuery({
    queryKey: ["distinct-districts"],
    queryFn: async () => {
      const res = await apiClient.get<string[]>("/fields/districts");
      return res.data;
    },
  });
}

export function useOverviewMetrics() {
  return useQuery({
    queryKey: ["overview-metrics"],
    queryFn: async () => {
      const res = await apiClient.get<OverviewMetrics>("/system/overview");
      return res.data;
    },
    staleTime: 120_000,
  });
}

export function useAlerts(unreadOnly = false) {
  return useQuery({
    queryKey: ["alerts", unreadOnly],
    queryFn: async () => {
      const res = await apiClient.get("/alerts", {
        params: unreadOnly ? { unread: true } : {},
      });
      return res.data;
    },
    refetchInterval: 30_000, // refresh every 30s
  });
}

export function useUnreadAlertCount() {
  return useQuery({
    queryKey: ["alerts-unread-count"],
    queryFn: async () => {
      const res = await apiClient.get<{ count: number }>("/alerts/unread-count");
      return res.data.count;
    },
    refetchInterval: 30_000,
    // Return 0 if API not yet available
    retry: false,
  });
}
