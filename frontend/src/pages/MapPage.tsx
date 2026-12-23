import './monitoring.css';
import { useEffect, useState, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import L from 'leaflet';
import { getMapData, listAllCases } from '../api/client';
import type { Case, DateRange, Geometry, LonLat, MapData } from '../api/types';
import { BAND_COLOR, useMap } from '../components/Maps';
import { forecastText } from '../lib/forecast';
import { toLatLng } from '../lib/geo';
import { BAND_LABELS, STATUS_LABELS } from '../lib/labels';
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

const titles = { cases: 'Cases', areas: 'Area boundaries', assets: 'Infrastructure assets', forecast: 'Forecast' };
const defaults: Layers = { cases: true, areas: true, assets: true, forecast: true };
function textLabel(value: string) {
  const node = document.createElement('span');
  node.textContent = value;
  return node;
}
function fit(map: L.Map, bounds: L.LatLngBounds) {
  if (bounds.isValid()) map.fitBounds(bounds.pad(0.1), { maxZoom: 16, animate: false });
  else map.setView([30.05, 31.25], 9, { animate: false });
}

function BigMap({ cases, data, layers }: { cases: Case[]; data: MapData; layers: Layers }) {
  const navigate = useNavigate();
  const instance = useRef<L.Map | null>(null);
  const extent = useRef(L.latLngBounds([]));
  const markers = useRef(new Map<string, L.CircleMarker>());
  const [selected, setSelected] = useState('');
  const [tileError, setTileError] = useState(false);
  const chosen = layers.cases ? cases.find((c) => c.id === selected) : undefined;
  const el = useMap((map) => {
    instance.current = map;
    map.setView([30.05, 31.25], 9);
    const nudge = () => map.getContainer().classList.toggle('zoomed-out', map.getZoom() < 15);
    map.on('zoomend', nudge);
    nudge();
    map.createPane('cases').style.zIndex = '625';
    map.eachLayer((layer) => {
      if (layer instanceof L.TileLayer) layer.on('tileerror', () => setTileError(true));
    });
    L.control.scale({ imperial: false }).addTo(map);
  }, []);
  useEffect(() => {
    const map = instance.current;
    if (!map) return;
    const observer =
      typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => map.invalidateSize({ animate: false })) : null;
    observer?.observe(map.getContainer());
    return () => observer?.disconnect();
  }, []);
  const initialized = useRef<L.Map | null>(null);
  useEffect(() => {
    const map = instance.current;
    if (!map) return;
    const group = L.layerGroup().addTo(map);
    markers.current.clear();
    const bounds = L.latLngBounds([]);
    if (layers.areas) {
      data.areas.forEach((a) => {
        const layer = shapeOf(a.geometry, '#0b5c5c', true).bindTooltip(textLabel(a.name)).addTo(group);
        bounds.extend(layer.getBounds());
      });
    }
    if (layers.assets) {
      data.assets.forEach((a) => {
        const layer = shapeOf(a.location, '#1c2733')
          .bindTooltip(textLabel(`${a.asset_name} (${a.asset_type}, criticality ${a.criticality ?? 'unknown'})`))
          .addTo(group);
        bounds.extend(layer.getBounds());
      });
    }
    if (layers.forecast) {
      cases.forEach((c) => {
        const f = data.forecasts[c.detection_id];
        if (!f) return;
        bounds.extend(toLatLng(c.point));
        L.circleMarker(toLatLng(c.point as LonLat), {
          radius: 14 + f.risk * 18,
          color: '#6941c6',
          weight: 2,
          dashArray: '4 4',
          fillOpacity: 0.1,
        })
          .bindTooltip(forecastText(f))
          .addTo(group);
      });
    }
    // Cases get their own pane above the asset icons, so an asset never blocks a click on a case.

    if (layers.cases) {
      cases.forEach((c) => {
        const band = bandOf(c);
        const at = toLatLng(c.point as LonLat);
        const marker = L.circleMarker(at, {
          radius: 9,
          pane: 'cases',
          color: BAND_COLOR[band],
          weight: 3,
          fillColor: '#fff',
          fillOpacity: 1,
        })
          .bindTooltip(textLabel(`${c.id.slice(0, 9)} · ${band === 'none' ? 'not ranked' : `${band} priority`}`))
          .on('click', () => navigate(`/cases/${c.id}`))
          .addTo(group);
        markers.current.set(c.id, marker);
        bounds.extend(at);
      });
    }

    extent.current = bounds;
    if (initialized.current !== map) {
      fit(map, bounds);
      initialized.current = map;
    }
    if (!layers.cases) setSelected('');
    return () => {
      group.remove();
    };
  }, [cases, data, layers, navigate]);
  return (
    <section className="gis-frame">
      <div className="gis-tools">
        <label>
          Locate case
          <select
            disabled={!layers.cases || !cases.length}
            value={chosen?.id ?? ''}
            onChange={(e) => {
              const id = e.target.value;
              markers.current.get(selected)?.closeTooltip();
              setSelected(id);
              const marker = markers.current.get(id);
              if (marker && instance.current) {
                instance.current.setView(marker.getLatLng(), 17, { animate: false });
                marker.openTooltip();
              } else if (instance.current) {
                markers.current.get(selected)?.closeTooltip();
                fit(instance.current, extent.current);
              }
            }}
          >
            <option value="">{layers.cases ? 'Select a case' : 'Cases hidden'}</option>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.id}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={() => {
            setSelected('');
            if (instance.current) {
              markers.current.get(selected)?.closeTooltip();
              fit(instance.current, extent.current);
            }
          }}
        >
          Fit visible layers
        </button>
      </div>
      {chosen && (
        <div className="gis-choice">
          <span>{STATUS_LABELS[chosen.status]}</span>
          <Link to={'/cases/' + chosen.id}>Open case →</Link>
        </div>
      )}
      <div ref={el} className="map" role="region" aria-label="Monitoring map" />
      {tileError && (
        <div role="status" className="gis-warning">
          Some background tiles could not load.{' '}
          <button
            onClick={() => {
              setTileError(false);
              instance.current?.eachLayer((l) => {
                if (l instanceof L.TileLayer) l.redraw();
              });
            }}
          >
            Retry tiles
          </button>
        </div>
      )}
      <div className="gis-key">
        {layers.cases &&
          (['high', 'medium', 'low', 'none'] as const).map((b) => (
            <span key={b}>
              <i className="dot" style={{ borderColor: BAND_COLOR[b] }} />
              {b === 'none' ? 'Not ranked' : BAND_LABELS[b] + ' priority'}
            </span>
          ))}
        {layers.areas && (
          <span>
            <i className="area-key" />
            Monitoring area
          </span>
        )}
        {layers.assets && (
          <span>
            <i className="asset-icon key" />
            Asset
          </span>
        )}
        {layers.forecast && (
          <span>
            <i className="dot forecast-key" />
            Larger rings indicate higher forecast risk
          </span>
        )}
        {!Object.values(layers).some(Boolean) && 'All layers are hidden. Enable a layer to see its data.'}
      </div>
    </section>
  );
}
export default function MapPage() {
  const { viewer } = useViewer();
  const [range, setRange] = useState<DateRange>({});
  const [layers, setLayers] = useState<Layers>(defaults);
  const [state, setState] = useState<{ cases: Case[]; data: MapData } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [retry, setRetry] = useState(0);
  const invalid = Boolean(range.from && range.to && range.from > range.to);

  useEffect(() => {
    setState(null);
    setError(null);
    if (invalid) return;
    let cancelled = false;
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
  }, [range, viewer, invalid, retry]);

  const counts = state
    ? {
        cases: state.cases.length,
        areas: state.data.areas.length,
        assets: state.data.assets.length,
        forecast: state.cases.filter((c) => state.data.forecasts[c.detection_id]).length,
      }
    : null;
  return (
    <div className="gis">
      <div className="gis-title">
        <div>
          <h1>Monitoring map</h1>
          <p>
            {viewer.role === 'reviewer' ? 'Explore cases assigned to you.' : 'Explore cases and nearby infrastructure.'}
          </p>
        </div>
        <button
          onClick={() => {
            setRange({});
            setLayers(defaults);
          }}
        >
          Reset map
        </button>
      </div>
      {counts && (
        <div className="gis-summary" role="status">
          {layers.cases ? counts.cases + ' ' + (counts.cases === 1 ? 'case' : 'cases') : 'Case markers hidden'}{' '}
          {range.from || range.to ? ' · ' + (range.from || 'Start') + ' – ' + (range.to || 'No end date') : ''}
        </div>
      )}
      <div className="gis-layout">
        <button
          className="gis-mobile"
          aria-expanded={expanded}
          aria-controls="gis-controls"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? 'Hide dates and layers' : 'Dates and layers'} {expanded ? '−' : '+'}
        </button>
        <aside id="gis-controls" data-expanded={expanded} aria-label="Map controls">
          <div className="gis-dates">
            <h2>Observation dates</h2>
            <label>
              Observed from
              <input
                type="date"
                value={range.from ?? ''}
                onChange={(e) => setRange({ ...range, from: e.target.value || undefined })}
              />
            </label>
            <label>
              Observed to
              <input
                type="date"
                value={range.to ?? ''}
                onChange={(e) => setRange({ ...range, to: e.target.value || undefined })}
              />
            </label>
          </div>
          <div className="gis-layers">
            <h2>Map layers</h2>
            {(Object.keys(titles) as (keyof Layers)[]).map((key) => (
              <label key={key}>
                <input
                  type="checkbox"
                  checked={layers[key]}
                  onChange={(e) => setLayers({ ...layers, [key]: e.target.checked })}
                />
                {titles[key]}
                <b aria-hidden="true">{counts?.[key] ?? '–'}</b>
              </label>
            ))}
          </div>
        </aside>
        {invalid ? (
          <p role="alert">The start date is after the end date. Choose an earlier start date.</p>
        ) : error ? (
          <div role="alert">
            Could not load the map. {error} <button onClick={() => setRetry(retry + 1)}>Try again</button>
          </div>
        ) : !state ? (
          <p className="sb-loading" role="status">Loading map…</p>
        ) : (
          <div className="gis-content">
            {!state.cases.length && (
              <p role="status">
                {range.from || range.to ? 'No cases match these dates.' : 'No cases available for this account.'}
              </p>
            )}
            <BigMap cases={state.cases} data={state.data} layers={layers} />
          </div>
        )}
      </div>
    </div>
  );
}
