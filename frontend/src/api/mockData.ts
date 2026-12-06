// Fictional sample data matching the Week 2 worked example. Not real locations or records.
import type { Case, Detection, LonLat, ReadyRecommendation, Recommendation } from './types';

const square = (lon: number, lat: number, d = 0.0006): LonLat[][] => [
  [
    [lon - d, lat - d],
    [lon + d, lat - d],
    [lon + d, lat + d],
    [lon - d, lat + d],
    [lon - d, lat - d],
  ],
];

const V = 'nbve-0.1-draft';
const T0 = '2026-12-01T09:00:00Z';

function ready(
  score: number,
  band: 'high' | 'medium' | 'low',
  factors: { E: number; U: number; I: number; R: number; Ur: number },
  ranked_actions: ReadyRecommendation['ranked_actions'],
  close_call = false,
  flags: string[] = [],
): Recommendation {
  return { status: 'ready_for_review', engine_version: V, priority: { score, band }, factors, ranked_actions, close_call, flags };
}

const pts: Record<string, LonLat> = {
  '1': [31.3, 30.08],
  '2': [31.22, 30.03],
  '3': [31.15, 30.01],
  '4': [31.26, 30.12],
  '5': [31.33, 30.0],
};

export const MOCK_CASES: Case[] = [
  {
    id: 'case-0001', detection_id: 'det-0001', status: 'ready_for_review', created_at: T0, updated_at: T0,
    origin_category: 'human_made', confidence: 0.92, change_type: 'construction', point: pts['1'],
    permit: { status: 'no_record', record_ref: null, checked_at: T0 },
    nearest_asset: { id: 'asset-12', name: 'Pipeline station', type: 'pipeline', criticality: 5, distance_m: 80, location: [31.3008, 30.0807] },
    before_image_id: 1, after_image_id: 2,
    recommendation: ready(0.84, 'high', { E: 0.92, U: 0.08, I: 0.97, R: 0.7, Ur: 0.69 }, [
      { action: 'A2', score: 0.9, reason: 'No permit record was found and the evidence is strong, so a records check is worth asking for.' },
      { action: 'A4', score: 0.67, reason: 'High impact and strong evidence, but a site visit costs the most.' },
      { action: 'A3', score: 0.66, reason: 'Cheap, but the existing evidence already looks clear.' },
    ]),
  },
  {
    id: 'case-0004', detection_id: 'det-0004', status: 'ready_for_review', created_at: T0, updated_at: T0,
    origin_category: 'uncertain', confidence: 0.78, change_type: 'other', point: pts['4'],
    permit: { status: 'not_applicable', record_ref: null, checked_at: null },
    nearest_asset: { id: 'asset-31', name: 'Substation', type: 'substation', criticality: 5, distance_m: 40, location: [31.2604, 30.1203] },
    before_image_id: 7, after_image_id: 8,
    recommendation: ready(0.67, 'high', { E: 0.55, U: 0.6, I: 1.0, R: 0.3, Ur: 0.59 }, [
      { action: 'A1', score: 0.5, reason: 'The origin is uncertain; a clearer image should settle it before anyone visits.' },
      { action: 'A3', score: 0.44, reason: 'An analyst can judge the existing evidence.' },
      { action: 'A4', score: 0.4, reason: 'The asset is critical, but the evidence is not strong enough yet.' },
    ]),
  },
  {
    id: 'case-0002', detection_id: 'det-0002', status: 'ready_for_review', created_at: T0, updated_at: T0,
    origin_category: 'human_made', confidence: 0.7, change_type: 'construction', point: pts['2'],
    permit: { status: 'insufficient_data', record_ref: null, checked_at: null },
    nearest_asset: { id: 'asset-07', name: 'Access road', type: 'road', criticality: 3, distance_m: 300, location: [31.2228, 30.0327] },
    before_image_id: 3, after_image_id: 4,
    recommendation: ready(0.4, 'medium', { E: 0.25, U: 0.75, I: 0.44, R: 0.5, Ur: 0.3 }, [
      { action: 'A1', score: 0.63, reason: 'Cloud cover weakens the evidence; a clearer image would resolve it.' },
      { action: 'A5', score: 0.6, reason: 'Impact is moderate, so waiting for the next pass is reasonable.' },
      { action: 'A2', score: 0.55, reason: 'A permit check is premature while the evidence is weak.' },
      { action: 'A3', score: 0.24, reason: 'There is little to review in a poor image.' },
    ], true, ['No forecast context']),
  },
  {
    id: 'case-0003', detection_id: 'det-0003', status: 'ready_for_review', created_at: T0, updated_at: T0,
    origin_category: 'natural', confidence: 0.88, change_type: 'land_disturbance', point: pts['3'],
    permit: { status: 'not_applicable', record_ref: null, checked_at: null },
    nearest_asset: null, before_image_id: 5, after_image_id: 6,
    recommendation: ready(0.32, 'low', { E: 0.88, U: 0.12, I: 0.1, R: 0, Ur: 0.72 }, [
      { action: 'A5', score: 0.68, reason: 'A natural change with strong evidence and no asset nearby.' },
      { action: 'A3', score: 0.45, reason: 'Nothing urgent for an analyst to confirm.' },
    ], false, ['No asset within range']),
  },
  {
    id: 'case-0005', detection_id: 'det-0005', status: 'needs_more_information', created_at: T0, updated_at: T0,
    origin_category: 'human_made', confidence: null, change_type: 'construction', point: pts['5'],
    permit: { status: 'insufficient_data', record_ref: null, checked_at: null },
    nearest_asset: null, before_image_id: 9, after_image_id: 10,
    recommendation: { status: 'needs_more_information', engine_version: V, missing: ['confidence'] },
  },
];

const det = (
  n: string, c: Case, area: number | null, quality: Detection['evidence']['quality_level'],
  cloud: number | null, forecast: Detection['forecast'],
): Detection => ({
  id: c.detection_id, before_image_id: c.before_image_id, after_image_id: c.after_image_id,
  observed_at: '2026-11-20T08:30:00Z',
  geometry: { type: 'Point', coordinates: pts[n] },
  footprint: { type: 'Polygon', coordinates: square(pts[n][0], pts[n][1]) },
  origin_category: c.origin_category, confidence: c.confidence, model_version: 'mock-model-0.1',
  change_type: c.change_type, area_m2: area,
  evidence: { cloud_cover_pct: cloud, resolution_m: 10, alignment_quality: 0.9, quality_level: quality },
  forecast,
});

const byId = Object.fromEntries(MOCK_CASES.map((c) => [c.id, c]));

export const MOCK_DETECTIONS: Detection[] = [
  det('1', byId['case-0001'], 1500, 'good', 5, { risk: 0.6, window_days: 90, uncertainty: 0.3 }),
  det('2', byId['case-0002'], 600, 'poor', 70, null),
  det('3', byId['case-0003'], 4000, 'good', 3, { risk: 0.3, window_days: 90, uncertainty: 0.4 }),
  det('4', byId['case-0004'], 900, 'fair', 25, { risk: 0.8, window_days: 90, uncertainty: 0.35 }),
  det('5', byId['case-0005'], null, 'unknown', null, null),
];
