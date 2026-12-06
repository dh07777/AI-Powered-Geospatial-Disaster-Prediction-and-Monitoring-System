export type RiskCategory = "low" | "moderate" | "high" | "critical";
export type DataOrigin = "historical_analysis" | "synthetic_simulation" | "live_observation";

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: "admin" | "analyst" | "viewer";
  is_active: boolean;
  created_at: string;
}

export interface Region {
  id: number;
  code: string;
  name: string;
  country: string;
  admin_level: string;
  centroid_lat: number;
  centroid_lon: number;
  bbox_json: number[];
  geometry_geojson: any;
  area_sq_km: number;
  population: number;
  elevation_mean_m: number;
  slope_mean_deg: number;
  land_cover_type: string;
}

export interface DisasterEvent {
  id: number;
  external_id?: string | null;
  hazard_type: string;
  title: string;
  region_id?: number | null;
  latitude: number;
  longitude: number;
  occurred_at: string;
  severity: RiskCategory;
  magnitude_or_intensity?: number | null;
  affected_population?: number | null;
  economic_loss_usd?: number | null;
  data_origin: DataOrigin;
  source_name: string;
  description: string;
  created_at: string;
}

export interface ShapContribution {
  feature: string;
  value: number;
  shap_value: number;
  importance_abs: number;
  direction: "increases_risk" | "decreases_risk";
}

export interface Prediction {
  id: number;
  region_id?: number | null;
  hazard_type: string;
  model_version_id?: number | null;
  latitude: number;
  longitude: number;
  probability: number;
  risk_score: number;
  risk_category: RiskCategory;
  confidence: number;
  data_origin: DataOrigin;
  data_freshness: string;
  coverage_note: string;
  limitations: string;
  input_features_json: Record<string, number>;
  shap_explanation_json: {
    method?: string;
    base_value?: number;
    contributions?: ShapContribution[];
    disclaimer?: string;
  };
  explanation_text: string;
  scenario_name?: string | null;
  created_by: string;
  created_at: string;
}

export interface EnvironmentalObservation {
  id: number;
  region_id?: number | null;
  observed_at: string;
  latitude: number;
  longitude: number;
  rainfall_mm?: number | null;
  rainfall_7d_mm?: number | null;
  temperature_c?: number | null;
  humidity_pct?: number | null;
  wind_speed_kmh?: number | null;
  pressure_hpa?: number | null;
  soil_moisture?: number | null;
  ndvi?: number | null;
  elevation_m?: number | null;
  slope_deg?: number | null;
  river_distance_m?: number | null;
  data_origin: DataOrigin;
  provenance_source: string;
}

export interface AnomalyItem {
  id: number;
  region_id?: number | null;
  observation_id?: number | null;
  detector_type: string;
  metric_name: string;
  observed_value: number;
  expected_range_json: Record<string, number>;
  anomaly_score: number;
  severity: RiskCategory;
  data_origin: DataOrigin;
  detected_at: string;
  description: string;
  is_resolved: boolean;
}

export interface AlertItem {
  id: number;
  region_id?: number | null;
  prediction_id?: number | null;
  anomaly_id?: number | null;
  hazard_type: string;
  severity: RiskCategory;
  title: string;
  message: string;
  notice_classification: string;
  threshold_used: number;
  metric_value: number;
  status: "active" | "acknowledged" | "resolved";
  acknowledged_by?: string | null;
  acknowledged_at?: string | null;
  resolved_by?: string | null;
  resolved_at?: string | null;
  resolution_note?: string | null;
  email_sent: boolean;
  created_at: string;
}

export interface DatasetItem {
  id: number;
  name: string;
  version: string;
  source_type: string;
  data_origin: DataOrigin;
  license: string;
  format: string;
  file_path: string;
  row_count: number;
  schema_json: Record<string, any>;
  checksum_sha256: string;
  coverage_notes: string;
  is_active: boolean;
  created_by?: string | null;
  created_at: string;
}

export interface ModelVersionItem {
  id: number;
  name: string;
  hazard_type: string;
  algorithm: string;
  version: string;
  status: "candidate" | "validated" | "production" | "archived";
  dataset_version: string;
  artifact_path: string;
  feature_names_json: string[];
  hyperparameters_json: Record<string, any>;
  metrics_json: Record<string, number>;
  confusion_matrix_json?: number[][] | null;
  calibration_data_json?: {
    mean_predicted_value?: number[];
    fraction_of_positives?: number[];
  } | null;
  limitations: string;
  trained_by: string;
  trained_at: string;
  promoted_at?: string | null;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
