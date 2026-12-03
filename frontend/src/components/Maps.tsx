import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import type { Case, Detection, NearestAsset } from '../api/types';

const BAND_COLOR = { high: '#b42318', medium: '#b54708', low: '#2f6f3e', none: '#475467' } as const;
const TILES = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const ATTRIBUTION = '&copy; OpenStreetMap contributors';
const toLatLng = ([lon, lat]: [number, number]): L.LatLngTuple => [lat, lon]; // GeoJSON is [lon, lat]

function useMap(build: (map: L.Map) => void, deps: unknown[]) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!el.current) return;
    const map = L.map(el.current);
    L.tileLayer(TILES, { maxZoom: 19, attribution: ATTRIBUTION }).addTo(map);
    build(map);
    return () => {
      map.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return el;
}

export function OverviewMap({ cases, onSelect }: { cases: Case[]; onSelect: (id: string) => void }) {
  const el = useMap(
    (map) => {
      const points: L.LatLngTuple[] = [];
      cases.forEach((c, i) => {
        const ll = toLatLng(c.point);
        points.push(ll);
        const band = c.recommendation.status === 'ready_for_review' ? c.recommendation.priority.band : 'none';
        L.circleMarker(ll, { radius: 10, color: BAND_COLOR[band], weight: 3, fillColor: '#fff', fillOpacity: 1 })
          .bindTooltip(`${i + 1} · ${c.id}${band === 'none' ? ' · not ranked' : ` · ${band} priority`}`)
          .on('click', () => onSelect(c.id))
          .addTo(map);
      });
      if (points.length) map.fitBounds(L.latLngBounds(points).pad(0.3));
      else map.setView([30.05, 31.25], 9);
    },
    [cases, onSelect],
  );
  return <div ref={el} className="map" role="region" aria-label="Map of cases" />;
}

export function DetailMap({ detection, asset }: { detection: Detection; asset: NearestAsset | null }) {
  const el = useMap(
    (map) => {
      const here = toLatLng(detection.geometry.coordinates);
      const bounds = L.latLngBounds([here]);
      if (detection.footprint) {
        const ring = detection.footprint.coordinates[0].map(toLatLng);
        L.polygon(ring, { color: '#0b5c5c', weight: 2, fillOpacity: 0.25 }).bindTooltip('Detected change').addTo(map);
        ring.forEach((p) => bounds.extend(p));
      } else {
        L.circleMarker(here, { radius: 8, color: '#0b5c5c' }).bindTooltip('Detected change').addTo(map);
      }
      if (asset) {
        const a = toLatLng(asset.location);
        L.circleMarker(a, { radius: 8, color: '#1c2733', fillColor: '#fff', fillOpacity: 1, weight: 3 })
          .bindTooltip(`${asset.name} (criticality ${asset.criticality}/5)`)
          .addTo(map);
        L.polyline([here, a], { color: '#1c2733', weight: 2, dashArray: '4 4' })
          .bindTooltip(`${asset.distance_m} m`, { permanent: true })
          .addTo(map);
        bounds.extend(a);
      }
      map.fitBounds(bounds.pad(0.6), { maxZoom: 17 });
    },
    [detection, asset],
  );
  return <div ref={el} className="map map-detail" role="region" aria-label="Location of the detected change" />;
}
