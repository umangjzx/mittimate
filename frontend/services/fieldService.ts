import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "./api";

export interface FieldSummary {
  id: string;
  field_name: string;
  crop?: string;
  area_ha?: number;
  district?: string;
  state?: string;
  centroid_lat?: number;
  centroid_lon?: number;
  status: string;
  latest_health_score?: number;
  latest_stress_class?: string;
  latest_prediction_date?: string;
  is_demo: boolean;
}

export interface PaginatedFields {
  items: FieldSummary[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface FieldGeoJSON {
  type: "FeatureCollection";
  features: any[];
}

// --- Queries ---

export function useFields(params?: Record<string, string | number | undefined>) {
  return useQuery({
    queryKey: ["fields", params],
    queryFn: async () => {
      const res = await apiClient.get<PaginatedFields>("/fields", { params });
      return res.data;
    },
  });
}

export function useField(id: string) {
  return useQuery({
    queryKey: ["field", id],
    queryFn: async () => {
      const res = await apiClient.get(`/fields/${id}`);
      return res.data;
    },
    enabled: !!id,
  });
}

export function useFieldsGeoJSON(filters?: Record<string, string | undefined>) {
  return useQuery({
    queryKey: ["fields-geojson", filters],
    queryFn: async () => {
      const res = await apiClient.get<FieldGeoJSON>("/fields/geojson", {
        params: filters,
      });
      return res.data;
    },
  });
}

export function useFieldHealth(fieldId: string) {
  return useQuery({
    queryKey: ["field-health", fieldId],
    queryFn: async () => {
      const res = await apiClient.get(`/fields/${fieldId}/health`);
      return res.data;
    },
    enabled: !!fieldId,
  });
}

export function useFieldTimeSeries(fieldId: string, days = 90) {
  return useQuery({
    queryKey: ["timeseries", fieldId, days],
    queryFn: async () => {
      const res = await apiClient.get(`/fields/${fieldId}/timeseries`, {
        params: { days },
      });
      return res.data;
    },
    enabled: !!fieldId,
  });
}

export function useFieldSatelliteImage(fieldId: string, style: "true_color" | "ndvi", enabled: boolean) {
  return useQuery({
    queryKey: ["satellite-image", fieldId, style],
    queryFn: async () => {
      const res = await apiClient.get(`/fields/${fieldId}/satellite-image`, {
        params: { style },
        timeout: 45_000,
      });
      return res.data;
    },
    enabled: !!fieldId && enabled,
    staleTime: 300_000,
    retry: false,
  });
}

export function useFieldAIInsight(fieldId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["ai-insight", fieldId],
    queryFn: async () => {
      const res = await apiClient.get(`/fields/${fieldId}/ai-insight`);
      return res.data;
    },
    enabled: !!fieldId && enabled,
    staleTime: 300_000,
    retry: false,
  });
}

export function useFieldRecommendations(fieldId: string) {
  return useQuery({
    queryKey: ["recommendations", fieldId],
    queryFn: async () => {
      const res = await apiClient.get(`/fields/${fieldId}/recommendations`);
      return res.data;
    },
    enabled: !!fieldId,
  });
}

export interface FarmerOption {
  farmer_id: string;
  name: string;
  email: string;
  district?: string | null;
}

// Staff-only (same roles that may create fields)
export function useFarmers(search: string) {
  return useQuery({
    queryKey: ["farmers", search],
    queryFn: async () => {
      const res = await apiClient.get<{ items: FarmerOption[]; total: number }>("/farmers", {
        params: { search: search || undefined },
      });
      return res.data;
    },
  });
}

// --- Mutations ---

export interface FieldGeometry {
  type: "Polygon";
  coordinates: number[][][];
}

export interface CreateFieldPayload {
  farmer_id: string;
  field_name: string;
  geometry: FieldGeometry;
  crop?: string;
  crop_variety?: string;
  sowing_date?: string;
  season?: string;
  district?: string;
  state?: string;
  taluka?: string;
  village?: string;
  soil_type?: string;
  notes?: string;
}

export function useCreateField() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: CreateFieldPayload) => {
      const res = await apiClient.post("/fields", payload);
      return res.data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["fields"] });
      qc.invalidateQueries({ queryKey: ["fields-geojson"] });
    },
  });
}

export function useAnalyzeField() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({
      fieldId,
      payload,
    }: {
      fieldId: string;
      payload?: object;
    }) => {
      const res = await apiClient.post(`/fields/${fieldId}/analyze`, payload ?? {});
      return res.data;
    },
    onSuccess: (_, { fieldId }) => {
      qc.invalidateQueries({ queryKey: ["field-health", fieldId] });
      qc.invalidateQueries({ queryKey: ["timeseries", fieldId] });
    },
  });
}

export function useJobStatus(jobId: string | null) {
  return useQuery({
    queryKey: ["job", jobId],
    queryFn: async () => {
      const res = await apiClient.get(`/jobs/${jobId}`);
      return res.data;
    },
    enabled: !!jobId,
    // TanStack Query v5: refetchInterval receives the Query object, not the data
    // directly — the live value is under query.state.data.
    refetchInterval: (query: any) => {
      const status = query.state.data?.status;
      return status === "QUEUED" || status === "RUNNING" ? 2000 : false;
    },
  });
}
