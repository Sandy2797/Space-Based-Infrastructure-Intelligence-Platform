// Types mirror the Week 3 API contract. Keep them in sync with the backend.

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
  action: ActionId;
  score: number;
  reason: string;
}

export interface ReadyRecommendation {
  status: 'ready_for_review';
  engine_version: string;
  priority: { score: number; band: Band };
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
  id: string;
  name: string;
  type: string;
  criticality: number; // 1 to 5, 5 = most critical (provisional scale)
  distance_m: number;
  location: LonLat; // contract addition: needed to draw the distance line
}

export interface Case {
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
  recommendation: Recommendation;
}

export interface Detection {
  id: string;
  before_image_id: number;
  after_image_id: number;
  observed_at: string;
  geometry: { type: 'Point'; coordinates: LonLat };
  footprint: { type: 'Polygon'; coordinates: LonLat[][] } | null;
  origin_category: OriginCategory;
  confidence: number | null;
  model_version: string;
  change_type: ChangeType | null;
  area_m2: number | null;
  evidence: {
    cloud_cover_pct: number | null;
    resolution_m: number | null;
    alignment_quality: number | null;
    quality_level: QualityLevel;
  };
  forecast: { risk: number; window_days: number; uncertainty: number } | null;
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
  q?: string;
}

export interface DecisionBody {
  decision: DecisionType;
  chosen_action?: ActionId;
  notes?: string;
}
