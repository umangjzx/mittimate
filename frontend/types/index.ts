/**
 * Shared TypeScript types across the frontend.
 * These mirror the Pydantic schemas from the backend API.
 */

// ---- Enums ----

export type UserRole =
  | "ADMIN"
  | "AGRONOMIST"
  | "FIELD_OFFICER"
  | "FARMER"
  | "RESEARCHER"
  | "VIEWER";

export type StressClass =
  | "HEALTHY"
  | "MILD_STRESS"
  | "MODERATE_STRESS"
  | "SEVERE_STRESS"
  | "NO_DATA";

export type StressDriver =
  | "WATER_STRESS"
  | "NUTRIENT_STRESS"
  | "POSSIBLE_PEST_DISEASE"
  | "POOR_ESTABLISHMENT"
  | "GENERAL_VIGOR_DECLINE"
  | "UNKNOWN"
  | "NONE";

export type HealthCategory =
  | "EXCELLENT"
  | "GOOD"
  | "WATCH"
  | "AT_RISK"
  | "CRITICAL";

export type Season = "KHARIF" | "RABI" | "ZAID" | "ANNUAL" | "OTHER";

export type FieldStatus = "ACTIVE" | "INACTIVE" | "FALLOW" | "UNDER_REVIEW";

export type JobStatus = "QUEUED" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED";

export type JobType =
  | "SATELLITE_ACQUISITION"
  | "FEATURE_ENGINEERING"
  | "STRESS_ANALYSIS"
  | "RECOMMENDATION"
  | "FULL_PIPELINE"
  | "REPORT_GENERATION"
  | "DEMO_PIPELINE";

// ---- User ----

export interface User {
  id: string;
  name: string;
  email: string;
  phone?: string;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
  updated_at: string;
}

// ---- Field ----

export interface GeoJSONGeometry {
  type: "Polygon" | "MultiPolygon";
  coordinates: number[][][];
}

export interface FieldSummary {
  id: string;
  field_name: string;
  crop?: string;
  area_ha?: number;
  district?: string;
  state?: string;
  centroid_lat?: number;
  centroid_lon?: number;
  status: FieldStatus;
  latest_health_score?: number;
  latest_stress_class?: StressClass;
  latest_prediction_date?: string;
  is_demo: boolean;
}

export interface Field extends FieldSummary {
  farmer_id: string;
  geometry?: GeoJSONGeometry;
  crop_variety?: string;
  sowing_date?: string;
  season?: Season;
  taluka?: string;
  village?: string;
  soil_type?: string;
  soil_texture?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

// ---- Satellite ----

export interface TimeSeriesPoint {
  date: string;
  ndvi?: number;
  gndvi?: number;
  evi?: number;
  savi?: number;
  ndre?: number;
  ndwi?: number;
  ndmi?: number;
  vv?: number;
  vh?: number;
  vh_vv_ratio?: number;
  rainfall_mm?: number;
  temperature_c?: number;
  cloud_percentage?: number;
  source: string;
  is_demo: boolean;
}

export interface TimeSeriesResponse {
  field_id: string;
  crop?: string;
  observations: TimeSeriesPoint[];
  baseline_mean_ndvi?: number;
  baseline_std_ndvi?: number;
  count: number;
  date_range_start?: string;
  date_range_end?: string;
  data_quality_note?: string;
}

// ---- Health ----

export interface EvidencePoint {
  indicator: string;
  value?: number;
  deviation?: string;
  interpretation: string;
  weight?: "PRIMARY" | "SUPPORTING" | "CONTEXTUAL";
}

export interface StressExplanation {
  stress_level: string;
  likely_driver: string;
  confidence_pct?: number;
  main_evidence: EvidencePoint[];
  contextual_note?: string;
  recommendation_action?: string;
  disclaimer: string;
}

export interface FieldHealthOverview {
  field_id: string;
  field_name: string;
  crop?: string;
  area_ha?: number;
  district?: string;
  sowing_date?: string;
  growth_stage?: string;
  health_score?: number;
  health_category?: HealthCategory;
  stress_class?: StressClass;
  stress_driver?: StressDriver;
  confidence?: number;
  latest_observation_date?: string;
  latest_ndvi?: number;
  ndvi_trend?: "IMPROVING" | "STABLE" | "DECLINING";
  explanation?: StressExplanation;
  top_recommendation?: string;
  data_quality_pct?: number;
  is_demo: boolean;
}

// ---- Recommendations ----

export interface RecommendationScoreBreakdown {
  root_complementarity?: number;
  nitrogen_benefit?: number;
  water_compatibility?: number;
  canopy_compatibility?: number;
  pest_benefit?: number;
  soil_compatibility?: number;
  stress_alignment?: number;
  drought_tolerance?: number;
  overall_score?: number;
}

export interface Recommendation {
  id: string;
  field_id: string;
  current_crop: string;
  recommended_crop: string;
  rank: number;
  compatibility_score?: number;
  confidence?: number;
  reason?: string;
  reason_structured?: string[];
  expected_benefits?: string;
  stress_alignment_note?: string;
  score_breakdown?: RecommendationScoreBreakdown;
  knowledge_base_version?: string;
  is_demo: boolean;
  created_at: string;
}

export interface RecommendationResponse {
  field_id: string;
  current_crop?: string;
  stress_context?: string;
  recommendations: Recommendation[];
  not_recommended?: Array<{ crop: string; reason: string }>;
  knowledge_base_version?: string;
  disclaimer: string;
}

// ---- Jobs ----

export interface Job {
  id: string;
  field_id?: string;
  job_type: JobType;
  status: JobStatus;
  progress_pct: number;
  current_step?: string;
  step_messages?: string[];
  created_at: string;
  started_at?: string;
  completed_at?: string;
  result?: Record<string, unknown>;
  error_message?: string;
}

// ---- Pagination ----

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

// ---- API Errors ----

export interface ApiError {
  error: string;
  message: string;
  details?: Record<string, unknown>;
  path?: string;
}
