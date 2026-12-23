import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import L from 'leaflet';
import { getMapData, listAllCases } from '../api/client';
import type { Case, DateRange, Geometry, LonLat, MapData } from '../api/types';
import { BAND_COLOR, useMap } from '../components/Maps';
import { forecastText } from '../lib/forecast';
import { toLatLng } from '../lib/geo';
import { BAND_LABELS } from '../lib/labels';
import { bandOf } from '../lib/stats';
import { useViewer } from '../viewer';

interface Layers {
  cases: boolean;
  areas: boolean;
  assets: boolean;
  forecast: boolean;
}

/** Turns any GeoJSON geometry into a Leaflet layer (GeoJSON order is handled by Leaflet here). */
function shapeOf(geometry: Geometry | MapData['assets'][number]['location'], color: string, dashed = false) {
  return L.geoJSON(geometry as GeoJSON.Geometry, {
    style: { color, weight: 2, fillOpacity: 0.05, dashArray: dashed ? '6 4' : undefined },
    pointToLayer: (_f, latlng) =>
      L.marker(latlng, { icon: L.divIcon({ className: 'asset-icon', iconSize: [14, 14] }) }),
  });
}

function BigMap({ cases, data, layers }: { cases: Case[]; data: MapData; layers: Layers }) {
  const navigate = useNavigate();
  const el = useMap(
    (map) => {
      map.setView([30.05, 31.25], 9); // shapes can only be drawn once the map has a view
      const bounds = L.latLngBounds([]);
      if (layers.areas) {
        data.areas.forEach((a) => {
          const layer = shapeOf(a.geometry, '#0b5c5c', true).bindTooltip(a.name).addTo(map);
          bounds.extend(layer.getBounds());
        });
      }
      if (layers.assets) {
        data.assets.forEach((a) => {
          const layer = shapeOf(a.location, '#1c2733')
            .bindTooltip(`${a.asset_name} (${a.asset_type}, criticality ${a.criticality ?? 'unknown'})`)
            .addTo(map);
          bounds.extend(layer.getBounds());
        });
      }
      if (layers.forecast) {
        cases.forEach((c) => {
          const f = data.forecasts[c.detection_id];
          if (!f) return;
          L.circleMarker(toLatLng(c.point as LonLat), {
            radius: 14 + f.risk * 18,
            color: '#6941c6',
            weight: 2,
            dashArray: '4 4',
            fillOpacity: 0.1,
          })
            .bindTooltip(forecastText(f))
            .addTo(map);
        });
      }
      // Cases get their own pane above the asset icons, so an asset never blocks a click on a case.
      map.createPane('cases').style.zIndex = '650';
      if (layers.cases) {
        cases.forEach((c) => {
          const band = bandOf(c);
          const at = toLatLng(c.point as LonLat);
          L.circleMarker(at, {
            radius: 9,
            pane: 'cases',
            color: BAND_COLOR[band],
            weight: 3,
            fillColor: '#fff',
            fillOpacity: 1,
          })
            .bindTooltip(`${c.id.slice(0, 9)} · ${band === 'none' ? 'not ranked' : `${band} priority`}`)
            .on('click', () => navigate(`/cases/${c.id}`))
            .addTo(map);
          bounds.extend(at);
        });
      }
      if (bounds.isValid()) map.fitBounds(bounds.pad(0.1), { maxZoom: 16 });
      // Zoomed out, an asset next to a case would sit under its circle, so its icon is nudged aside.
      const nudge = () => map.getContainer().classList.toggle('zoomed-out', map.getZoom() < 15);
      map.on('zoomend', nudge);
      nudge();
    },
    [cases, data, layers],
  );
  return <div ref={el} className="map map-full" role="region" aria-label="Monitoring map" />;
}

export default function MapPage() {
  const { viewer } = useViewer();
  const [range, setRange] = useState<DateRange>({});
  const [layers, setLayers] = useState<Layers>({ cases: true, areas: true, assets: true, forecast: true });
  const [state, setState] = useState<{ cases: Case[]; data: MapData } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const invalid = Boolean(range.from && range.to && range.from > range.to);

  useEffect(() => {
    if (invalid) return;
    let cancelled = false;
    setError(null);
    Promise.all([listAllCases(), getMapData(range)])
      .then(([cases, data]) => {
        // Cases come from the role-scoped list; the date range only narrows them.
        const inRange = new Set(data.detectionIds);
        if (!cancelled) setState({ cases: cases.filter((c) => inRange.has(c.detection_id)), data });
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [range, viewer, invalid]);

  return (
    <>
      <h1>Monitoring map</h1>
      <form className="card filters" onSubmit={(e) => e.preventDefault()}>
        <label>
          Observed from
          <input
            type="date"
            value={range.from ?? ''}
            onChange={(e) => setRange((r) => ({ ...r, from: e.target.value || undefined }))}
          />
        </label>
        <label>
          Observed to
          <input
            type="date"
            value={range.to ?? ''}
            onChange={(e) => setRange((r) => ({ ...r, to: e.target.value || undefined }))}
          />
        </label>
        {(Object.keys(layers) as (keyof Layers)[]).map((k) => (
          <label className="check" key={k}>
            <input
              type="checkbox"
              checked={layers[k]}
              onChange={(e) => setLayers((l) => ({ ...l, [k]: e.target.checked }))}
            />
            {{ cases: 'Cases', areas: 'Area boundaries', assets: 'Infrastructure assets', forecast: 'Forecast' }[k]}
          </label>
        ))}
      </form>
      {invalid && (
        <p className="error" role="alert">
          The start date is after the end date.
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          Could not load the map: {error}
        </p>
      )}
      {!state ? (
        !error && <p role="status">Loading map…</p>
      ) : (
        <>
          <p className="muted small" role="status">
            {state.cases.length} case{state.cases.length === 1 ? '' : 's'} shown.
          </p>
          <BigMap cases={state.cases} data={state.data} layers={layers} />
          <ul className="legend" aria-label="Map legend">
            {(['high', 'medium', 'low', 'none'] as const).map((b) => (
              <li key={b}>
                <span className="dot" style={{ borderColor: BAND_COLOR[b] }} />
                {b === 'none' ? 'Not ranked' : `${BAND_LABELS[b]} priority`}
              </li>
            ))}
            <li>
              <span className="asset-icon key" />
              Infrastructure asset
            </li>
            <li>
              <span className="area-key" />
              Monitoring area
            </li>
            <li>
              <span className="dot forecast-key" />
              Forecast risk (bigger is higher)
            </li>
          </ul>
        </>
      )}
    </>
  );
}
