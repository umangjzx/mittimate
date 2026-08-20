/**
 * System service — health/status flags shared across the UI (demo mode, etc).
 */
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "./api";

export interface SystemHealth {
  status: string;
  version: string;
  environment: string;
  demo_mode: boolean;
  services: Record<string, string>;
}

export function useSystemHealth() {
  return useQuery({
    queryKey: ["system-health"],
    queryFn: async () => {
      const res = await apiClient.get<SystemHealth>("/system/health");
      return res.data;
    },
    staleTime: 120_000,
  });
}

export interface PipelineHealth {
  gee_status: string;
  demo_mode: boolean;
  total_fields: number;
  fields_with_observations: number;
  fields_without_observations: number;
  stale_fields_count: number;
  stale_threshold_days: number;
}

export function usePipelineHealth() {
  return useQuery({
    queryKey: ["pipeline-health"],
    queryFn: async () => {
      const res = await apiClient.get<PipelineHealth>("/system/pipeline-health");
      return res.data;
    },
    staleTime: 60_000,
  });
}

export interface SystemConfig {
  note: string;
  app: { version: string; environment: string; demo_mode: boolean };
  satellite: {
    gee_demo_mode: boolean;
    max_cloud_percentage: number;
    min_observations_for_baseline: number;
  };
  weather: { provider: string };
  anomaly_thresholds: { mild: number; moderate: number; severe: number };
  health_score_bands: {
    excellent_min: number;
    good_min: number;
    watch_min: number;
    at_risk_min: number;
  };
  alerting: { email_enabled: boolean; sms_enabled: boolean; cooldown_days: number };
  recommendations: { knowledge_base_version: string };
}

export function useSystemConfig() {
  return useQuery({
    queryKey: ["system-config"],
    queryFn: async () => {
      const res = await apiClient.get<SystemConfig>("/system/config");
      return res.data;
    },
    staleTime: 300_000,
  });
}
