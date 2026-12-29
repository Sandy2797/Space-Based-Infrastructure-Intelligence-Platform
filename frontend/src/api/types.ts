// Types mirror the backend schemas (app/schemas/ on feature/backend-assignment and later).

export type OriginCategory = 'human_made' | 'natural' | 'uncertain';
export type ChangeType = 'construction' | 'demolition' | 'land_disturbance' | 'other';
export type QualityLevel = 'good' | 'fair' | 'poor' | 'unknown';
export type PermitStatus = 'matched' | 'mismatch' | 'no_record' | 'insufficient_data' | 'not_applicable';
export type Band = 'high' | 'medium' | 'low';
export type ActionId = 'A1' | 'A2' | 'A3' | 'A4' | 'A5';
export type DecisionType = 'choose_action' | 'confirm_change' | 'dismiss';

export type CaseStatus =
  | 'new'
  | 'needs_more_information'
  | 'ready_for_review'
  | 'in_review'
  | 'awaiting_verification'
  | 'confirmed_change'
  | 'dismissed'
  | 'closed';

/** GeoJSON order: [longitude, latitude], EPSG:4326 */
export type LonLat = [number, number];

export interface RankedAction {
  effort?: number | null;
  effort_level?: 'low' | 'medium' | 'high' | null;
  action: ActionId;
  score: number;
  reason: string;
}

export interface ReadyRecommendation {
  unrated_asset_in_range?: boolean | null;
  status: 'ready_for_review';
  engine_version: string;
  priority: { score: number; band: Band };
  permit_status?: PermitStatus; // reported by the backend engine
  factors: { E: number; U: number; I: number; R: number; Ur: number };
  ranked_actions: RankedAction[];
  close_call: boolean;
  flags: string[];
}

export interface NeedsInfoRecommendation {
  status: 'needs_more_information';
  engine_version: string;
  missing: string[];
}

export type Recommendation = ReadyRecommendation | NeedsInfoRecommendation;

export interface Permit {
  status: PermitStatus;
  record_ref: string | null;
  checked_at: string | null;
}

export interface NearestAsset {
  id: number;
  name: string;
  type: string;
  criticality: number | null; // 1 to 5, 5 = most critical (provisional scale); null = unknown
  distance_m: number;
  location: LonLat; // contract addition: needed to draw the distance line
}

export interface Reviewer {
  id: string;
  name: string | null;
}

export type Role = 'admin' | 'analyst' | 'reviewer';

/** The signed-in user, or a simulated one in sample-data mode. */
export interface Viewer {
  email?: string;
  id: string;
  role: Role;
  label: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: Role;
  status: string;
}

export interface HistoryEvent {
  type: 'case_created' | 'decision_recorded' | 'recommendation_recomputed' | 'assignment_changed';
  occurred_at: string;
  actor_id: string | null;
  from_status: CaseStatus | null;
  to_status: CaseStatus;
  details: Record<string, unknown>;
}

export interface Case {
  forecast?: Detection['forecast'];
  id: string;
  detection_id: string;
  status: CaseStatus;
  created_at: string;
  updated_at: string;
  origin_category: OriginCategory;
  confidence: number | null;
  change_type: ChangeType | null;
  point: LonLat; // contract addition: copied from the detection for map markers
  permit: Permit;
  nearest_asset: NearestAsset | null;
  before_image_id: number;
  after_image_id: number;
  assigned_reviewer_id: string | null;
  assigned_reviewer: Reviewer | null;
  assignment_status: 'assigned' | 'unassigned';
  recommendation: Recommendation;
}

export type Geometry =
  | { type: 'Point'; coordinates: LonLat }
  | { type: 'Polygon'; coordinates: LonLat[][] }
  | { type: 'MultiPolygon'; coordinates: LonLat[][][] };

export interface Detection {
  component_id?: number | null;
  pixel_count?: number | null;
  change_score?: number | null;
  threshold?: Record<string, unknown> | null;
  id: string;
  before_image_id: number;
  after_image_id: number;
  observed_at: string;
  geometry: Geometry;
  footprint: { type: 'Polygon'; coordinates: LonLat[][] } | null;
  origin_category: OriginCategory;
  quality_level: QualityLevel;
  quality_flags?: string[] | null;
  evidence_quality?: Record<string, unknown> | null;
  confidence: number | null;
  model_version: string;
  change_type: ChangeType | null;
  area_m2: number | null;
  forecast: { risk: number; window_days: number; uncertainty: number; model_version?: string | null } | null;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface CaseFilters {
  status?: CaseStatus;
  band?: Band;
  origin_category?: OriginCategory;
  permit_status?: PermitStatus;
  assigned_to?: string; // 'unassigned', 'me' or a reviewer id
  q?: string;
}

export interface DecisionBody {
  decision: DecisionType;
  chosen_action?: ActionId;
  notes?: string;
}

export interface DateRange {
  from?: string; // YYYY-MM-DD, by observation date (UTC)
  to?: string;
}

export interface MonitoringArea {
  id: number;
  name: string;
  geometry: Geometry;
}

export interface Asset {
  id: number;
  monitoring_area_id: number;
  asset_name: string;
  asset_type: string;
  criticality: number | null;
  location: { type: string; coordinates: unknown };
}

export interface MapData {
  areas: MonitoringArea[];
  assets: Asset[];
  detectionIds: string[];
  forecasts: Record<string, NonNullable<Detection['forecast']>>;
}

export interface SatelliteImage {
  id: number;
  provider: string;
  file_reference?: string; // Sandy plans to remove this from responses
  acquired_at: string;
  width: number;
  height: number;
}

export type Side = 'before' | 'after';
