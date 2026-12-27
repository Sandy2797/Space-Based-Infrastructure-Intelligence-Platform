export const statuses = ['Pending', 'Held', 'Approved', 'Excluded'] as const;
export type Status = (typeof statuses)[number];
export type Site = {
  id: string;
  names: string[];
  kind: string;
  geometry: GeoJSON.Point | GeoJSON.Polygon;
  initial: 'Pending' | 'Held';
  note: string;
  warnings: string[];
};
export type Entry = { revision?: number; id: string; status: Status; evidence: string; reviewer: string; at: string };
export type Review = { format: 'area9-review-v1'; snapshot: string; asOf: string; sites: Site[]; history: Entry[] };

function label(v: unknown): v is string {
  return typeof v === 'string' && !!v.trim() && v.length <= 2000;
}
function point(p: unknown): boolean {
  return (
    Array.isArray(p) &&
    p.length === 2 &&
    p.every(Number.isFinite) &&
    p[0] >= 31.55 &&
    p[0] <= 31.85 &&
    p[1] >= 29.9 &&
    p[1] <= 30.15
  );
}
function validGeometry(g: Site['geometry']) {
  if (g?.type === 'Point') return point(g.coordinates);
  return (
    g?.type === 'Polygon' &&
    Array.isArray(g.coordinates) &&
    g.coordinates.length > 0 &&
    g.coordinates.every(
      (r) =>
        Array.isArray(r) &&
        r.length >= 4 &&
        r.every(point) &&
        r[0][0] === r[r.length - 1][0] &&
        r[0][1] === r[r.length - 1][1],
    )
  );
}

export function parseReview(text: string): Review {
  const data: Review = JSON.parse(text);
  if (
    data?.format !== 'area9-review-v1' ||
    !label(data.snapshot) ||
    !/^[a-f0-9]{64}$/.test(data.snapshot) ||
    !label(data.asOf) ||
    !Number.isFinite(Date.parse(data.asOf)) ||
    !Array.isArray(data.sites) ||
    !data.sites.length ||
    data.sites.length > 500 ||
    !Array.isArray(data.history)
  )
    throw Error('Invalid review');
  const ids = new Set<string>();
  for (const s of data.sites) {
    if (
      !label(s.id) ||
      !/^(node|way|relation)\/\d+$/.test(s.id) ||
      ids.has(s.id) ||
      !Array.isArray(s.names) ||
      !s.names.length ||
      !s.names.every(label) ||
      !label(s.kind) ||
      !['Pending', 'Held'].includes(s.initial) ||
      !label(s.note) ||
      !Array.isArray(s.warnings) ||
      !s.warnings.every(label) ||
      !validGeometry(s.geometry)
    )
      throw Error('Invalid site');
    ids.add(s.id);
  }
  for (const row of data.history) {
    if (
      !ids.has(row.id) ||
      !statuses.includes(row.status) ||
      !label(row.evidence) ||
      !label(row.reviewer) ||
      !label(row.at) ||
      !Number.isFinite(Date.parse(row.at))
    )
      throw Error('Invalid history');
  }
  return data;
}
