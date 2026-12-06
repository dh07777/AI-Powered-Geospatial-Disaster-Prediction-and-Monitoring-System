from datetime import datetime
from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class MessageResponse(BaseModel):
    message: str
    detail: Optional[dict[str, Any]] = None


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: "UserOut"


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RegionOut(BaseModel):
    id: int
    code: str
    name: str
    country: str
    admin_level: str
    centroid_lat: float
    centroid_lon: float
    bbox_json: list[float]
    geometry_geojson: dict[str, Any]
    area_sq_km: float
    population: int
    elevation_mean_m: float
    slope_mean_deg: float
    land_cover_type: str

    model_config = {"from_attributes": True}


class DisasterEventCreate(BaseModel):
    hazard_type: str = Field(..., pattern="^(flood|landslide|wildfire|drought|extreme_rainfall|cyclone|earthquake)$")
    title: str = Field(..., min_length=3, max_length=255)
    region_id: Optional[int] = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    occurred_at: datetime
    severity: str = Field(..., pattern="^(low|moderate|high|critical)$")
    magnitude_or_intensity: Optional[float] = None
    affected_population: Optional[int] = Field(default=None, ge=0)
    economic_loss_usd: Optional[float] = Field(default=None, ge=0.0)
    data_origin: str = Field(default="historical_analysis", pattern="^(historical_analysis|synthetic_simulation|live_observation)$")
    source_name: str = Field(default="manual_entry", min_length=2, max_length=128)
    description: str = ""


class DisasterEventOut(BaseModel):
    id: int
    external_id: Optional[str]
    hazard_type: str
    title: str
    region_id: Optional[int]
    latitude: float
    longitude: float
    occurred_at: datetime
    severity: str
    magnitude_or_intensity: Optional[float]
    affected_population: Optional[int]
    economic_loss_usd: Optional[float]
    data_origin: str
    source_name: str
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PredictionRequest(BaseModel):
    hazard_type: str = Field(..., pattern="^(flood|landslide|wildfire|drought|extreme_rainfall|cyclone)$")
    region_id: Optional[int] = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    features: dict[str, float] = Field(default_factory=dict)
    data_origin: str = Field(default="synthetic_simulation", pattern="^(historical_analysis|synthetic_simulation|live_observation)$")
    scenario_name: Optional[str] = Field(default=None, max_length=128)
    model_version_id: Optional[int] = None
    create_alert_if_high: bool = True


class ShapFeatureContribution(BaseModel):
    feature: str
    value: float
    shap_value: float
    direction: str
    importance_abs: float


class PredictionOut(BaseModel):
    id: int
    region_id: Optional[int]
    hazard_type: str
    model_version_id: Optional[int]
    latitude: float
    longitude: float
    probability: float
    risk_score: float
    risk_category: str
    confidence: float
    data_origin: str
    data_freshness: str
    coverage_note: str
    limitations: str
    input_features_json: dict[str, Any]
    shap_explanation_json: dict[str, Any]
    explanation_text: str
    scenario_name: Optional[str]
    created_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


class EnvironmentalObservationOut(BaseModel):
    id: int
    region_id: Optional[int]
    dataset_id: Optional[int]
    observed_at: datetime
    latitude: float
    longitude: float
    rainfall_mm: Optional[float]
    rainfall_7d_mm: Optional[float]
    temperature_c: Optional[float]
    humidity_pct: Optional[float]
    wind_speed_kmh: Optional[float]
    pressure_hpa: Optional[float]
    soil_moisture: Optional[float]
    ndvi: Optional[float]
    elevation_m: Optional[float]
    slope_deg: Optional[float]
    river_distance_m: Optional[float]
    data_origin: str
    provenance_source: str

    model_config = {"from_attributes": True}


class AnomalyOut(BaseModel):
    id: int
    region_id: Optional[int]
    observation_id: Optional[int]
    detector_type: str
    metric_name: str
    observed_value: float
    expected_range_json: dict[str, float]
    anomaly_score: float
    severity: str
    data_origin: str
    detected_at: datetime
    description: str
    is_resolved: bool

    model_config = {"from_attributes": True}


class AlertOut(BaseModel):
    id: int
    region_id: Optional[int]
    prediction_id: Optional[int]
    anomaly_id: Optional[int]
    hazard_type: str
    severity: str
    title: str
    message: str
    notice_classification: str
    threshold_used: float
    metric_value: float
    status: str
    acknowledged_by: Optional[str]
    acknowledged_at: Optional[datetime]
    resolved_by: Optional[str]
    resolved_at: Optional[datetime]
    resolution_note: Optional[str]
    email_sent: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertActionRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=500)


class DatasetOut(BaseModel):
    id: int
    name: str
    version: str
    source_type: str
    data_origin: str
    license: str
    format: str
    file_path: str
    row_count: int
    schema_json: dict[str, Any]
    checksum_sha256: str
    coverage_notes: str
    is_active: bool
    created_by: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class IngestionJobOut(BaseModel):
    id: int
    dataset_id: Optional[int]
    source_name: str
    source_url: str
    status: str
    records_ingested: int
    records_rejected: int
    validation_summary_json: dict[str, Any]
    error_message: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    triggered_by: str

    model_config = {"from_attributes": True}


class ModelVersionOut(BaseModel):
    id: int
    name: str
    hazard_type: str
    algorithm: str
    version: str
    status: str
    dataset_version: str
    artifact_path: str
    calibrator_path: Optional[str]
    feature_names_json: list[str]
    hyperparameters_json: dict[str, Any]
    metrics_json: dict[str, Any]
    confusion_matrix_json: Optional[list[list[int]]]
    calibration_data_json: Optional[dict[str, Any]]
    limitations: str
    trained_by: str
    trained_at: datetime
    promoted_at: Optional[datetime]

    model_config = {"from_attributes": True}


class TrainModelRequest(BaseModel):
    hazard_type: str = Field(..., pattern="^(flood|landslide|wildfire|drought|extreme_rainfall|cyclone|satellite_cnn)$")
    algorithm: str = Field(..., pattern="^(random_forest|xgboost|lightgbm|lstm|gru|cnn)$")
    dataset_path: Optional[str] = None
    test_size: float = Field(default=0.2, ge=0.1, le=0.4)
    val_size: float = Field(default=0.15, ge=0.1, le=0.3)
    random_state: int = Field(default=42, ge=0)
    hyperparameters: dict[str, Any] = Field(default_factory=dict)


class SettingUpdateRequest(BaseModel):
    value_json: dict[str, Any]
    description: Optional[str] = None
