import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { useViewer } from '../viewer';
import { parseReview, statuses, type Review, type Site, type Status } from '../lib/assetReview';
import './assetReview.css';
import { assetReviews, recordAssetReview } from '../api/live';
import { ApiError } from '../api/errors';

function databaseReview(raw: unknown) {
  const data = parseReview(JSON.stringify(raw));
  if (data.history.some((r) => !Number.isSafeInteger(r.revision) || (r.revision ?? 0) <= 0)) throw Error();
  return data;
}

const colors = { Pending: '#245b9c', Held: '#a6600b', Approved: '#047769', Excluded: '#9f3643' };
function SiteMap({
  sites,
  selected,
  choose,
  online,
}: {
  sites: Site[];
  selected: string;
  choose: (id: string) => void;
  online: boolean;
}) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const selectedBounds = useRef<L.LatLngBounds | null>(null);
  const [tileError, setTileError] = useState(false);
  useEffect(() => {
    const m = L.map(el.current!, { zoomAnimation: false, maxZoom: 19, minZoom: 8, attributionControl: false });
    map.current = m;
    const area = L.latLngBounds([29.9, 31.55], [30.15, 31.85]);
    L.rectangle(area, { color: '#527fa0', dashArray: '5 6', weight: 1.5, fill: false, interactive: false }).addTo(m);
    m.fitBounds(area);
    L.control.scale({ imperial: false }).addTo(m);
    const resize = new ResizeObserver(() => m.invalidateSize());
    resize.observe(el.current!);
    return () => {
      resize.disconnect();
      m.remove();
      map.current = null;
    };
  }, []);
  useEffect(() => {
    if (!online || !map.current) return;
    const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 })
      .on('tileerror', () => setTileError(true))
      .addTo(map.current);
    return () => {
      tiles.remove();
    };
  }, [online]);
  useEffect(() => {
    const m = map.current!;
    const group = L.layerGroup().addTo(m);
    selectedBounds.current = null;
    for (const s of [...sites].sort((a, b) => Number(a.id === selected) - Number(b.id === selected))) {
      const active = s.id === selected;
      const color = active ? '#006e68' : '#254e77';
      const layer = L.geoJSON(s.geometry, {
        style: { color, weight: 2, fillOpacity: 0.22 },
        pointToLayer: (_, ll) => L.circleMarker(ll, { radius: 3, color }),
      });
      const bounds = layer.getBounds();
      const marker = L.circleMarker(bounds.getCenter(), {
        color: '#fff',
        weight: 2,
        fillOpacity: 1,
        fillColor: color,
        radius: active ? 9 : 6,
      });
      if (active) {
        selectedBounds.current = bounds;
        L.circleMarker(bounds.getCenter(), { radius: 15, color, weight: 2, interactive: false }).addTo(group);
        if (!m.getBounds().contains(bounds)) m.fitBounds(bounds, { maxZoom: 16, padding: [24, 24] });
      }
      const caption = document.createElement('bdi');
      caption.textContent = s.names[0].split(',')[0];
      marker.bindTooltip(caption, { permanent: active, direction: 'top', offset: [0, -12] });
      for (const shape of [layer, marker]) shape.on('click', () => choose(s.id)).addTo(group);
    }
    const fitLabel = () => {
      const label = m.getContainer().querySelector<HTMLElement>('.leaflet-tooltip');
      if (!label) return;
      label.style.translate = 'none';
      const box = label.getBoundingClientRect();
      const frame = m.getContainer().getBoundingClientRect();
      const dx = Math.max(frame.left + 5 - box.left, Math.min(0, frame.right - 5 - box.right));
      const dy = Math.max(frame.top + 5 - box.top, Math.min(0, frame.bottom - 5 - box.bottom));
      label.style.translate = dx + 'px ' + dy + 'px';
    };
    fitLabel();
    m.on('moveend resize zoomend', fitLabel);
    return () => {
      m.off('moveend resize zoomend', fitLabel);
      group.remove();
    };
  }, [sites, selected, choose]);
  return (
    <div>
      <div ref={el} className="ar-map" role="region" aria-label="Area 9 candidate map" />
      <div className="ar-tools">
        <button
          type="button"
          onClick={() =>
            map.current?.fitBounds([
              [29.9, 31.55],
              [30.15, 31.85],
            ])
          }
        >
          Entire area
        </button>
        <button
          type="button"
          onClick={() =>
            selectedBounds.current && map.current?.fitBounds(selectedBounds.current, { maxZoom: 17, padding: [30, 30] })
          }
        >
          Zoom to site
        </button>
        <small>
          ©{' '}
          <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
            OpenStreetMap contributors
          </a>{' '}
          · ODbL
        </small>
      </div>
      {online && tileError && <p role="status">Some map tiles could not load. Site outlines remain available.</p>}
    </div>
  );
}

function Decision({
  site,
  status,
  save,
  server,
  busy,
}: {
  server: boolean;
  busy: boolean;
  site: Site;
  status: Status;
  save: (s: Status, e: string) => void;
}) {
  const [next, setNext] = useState<Status>(status);
  const [note, setNote] = useState('');
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!busy && note.trim()) {
          save(next, note.trim());
          if (!server) setNote('');
        }
      }}
    >
      <label>
        {server ? 'Review decision' : 'Draft decision'}
        <select value={next} onChange={(e) => setNext(e.target.value as Status)}>
          {statuses
            .filter((s) => !server || s !== 'Approved')
            .map((s) => (
              <option key={s}>{s}</option>
            ))}
        </select>
      </label>
      <label>
        Evidence or reason
        <textarea
          required
          maxLength={1500}
          dir="auto"
          rows={3}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Record the source and what it confirms."
        />
      </label>
      {next === 'Approved' && (
        <p className="ar-flag">Draft only. Server clearance and a separate approval are required for import.</p>
      )}
      <button
        className="ar-primary"
        disabled={busy || !note.trim() || (server && next === 'Approved')}
        aria-label={'Record decision for ' + site.names[0]}
      >
        {server ? 'Save decision' : 'Record draft'}
      </button>
    </form>
  );
}

export default function AssetReview({ active }: { active: boolean }) {
  const { viewer } = useViewer();
  const server = import.meta.env.VITE_ASSET_REVIEW_DB === 'true';
  const [review, setReview] = useState<Review>();
  const [id, setId] = useState('');
  const [filter, setFilter] = useState('All');
  const [term, setTerm] = useState('');
  const [online, setOnline] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [notice, setNotice] = useState('');
  const file = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);
  const rows = useMemo(() => {
    if (!review) return [];
    const latest = new Map(review.history.map((entry) => [entry.id, entry.status]));
    return review.sites.map((s) => ({ ...s, status: latest.get(s.id) ?? s.initial }));
  }, [review]);
  const sites = useMemo(
    () =>
      rows.filter(
        (s) =>
          (filter === 'All' || s.status === filter) &&
          [s.id, ...s.names, s.kind].join(' ').toLowerCase().includes(term.trim().toLowerCase()),
      ),
    [rows, filter, term],
  );
  const site = sites.find((s) => s.id === id) ?? sites[0];
  useEffect(() => {
    if (!dirty) return;
    const leave = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    window.addEventListener('beforeunload', leave);
    return () => window.removeEventListener('beforeunload', leave);
  }, [dirty]);
  if (viewer.role !== 'admin') return null;
  async function sync(choice?: Parameters<typeof recordAssetReview>[0]) {
    if (loading) return;
    setLoading(true);
    setNotice(choice ? 'Saving decision…' : 'Loading database history…');
    try {
      const data = databaseReview(await (choice ? recordAssetReview(choice) : assetReviews()));
      setReview(data);
      if (choice) {
        setFilter('All');
        setId(choice.id);
      }
      setNotice(choice ? 'Decision saved to database for ' + choice.id : 'Database history loaded.');
    } catch (error) {
      setNotice(
        error instanceof ApiError && error.status === 409
          ? 'Review changed. Copy your evidence, reload and check the latest decision.'
          : 'Database review unavailable. Reload to verify the saved state before retrying.',
      );
    } finally {
      setLoading(false);
    }
  }
  async function open(input: File) {
    if (dirty && !window.confirm('Discard drafts that have not been exported?')) return;
    setLoading(true);
    try {
      if (input.size > 10_000_000) throw Error();
      const next = parseReview(await input.text());
      setReview(next);
      setId(next.sites[0].id);
      setTerm('');
      setFilter('All');
      setOnline(false);
      setDirty(false);
      setNotice('Review loaded. Decisions stay in this tab until exported.');
    } catch {
      setNotice('Could not load this review. Choose a valid Area 9 review JSON under 10 MB.');
    } finally {
      setLoading(false);
    }
  }
  function download() {
    if (!review) return;
    const a = document.createElement('a');
    const url = URL.createObjectURL(new Blob([JSON.stringify(review, null, 2)], { type: 'application/json' }));
    a.href = url;
    a.download = 'Area9-Review-' + new Date().toISOString().replace(/[:.]/g, '-') + '.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 3000);
    setDirty(false);
    setNotice('Download requested. Check your saved file before leaving.');
  }
  return (
    <div className="ar">
      <div className="ar-top">
        <div>
          <small>AREA 9 · {server ? 'DATABASE REVIEW' : 'LOCAL REVIEW'}</small>
          <h2>Infrastructure assets</h2>
          <p>
            {server
              ? 'Decisions are saved to the review registry. Asset imports and approvals are disabled.'
              : 'Draft decisions only. Database imports are disabled.'}
          </p>
        </div>
        <div className="ar-tools">
          {server ? (
            <button disabled={loading} onClick={() => void sync()}>
              {review ? 'Reload history' : 'Load database review'}
            </button>
          ) : (
            <>
              <input
                type="file"
                hidden
                ref={file}
                aria-label="Review JSON"
                accept=".json"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = '';
                  if (f) void open(f);
                }}
              />
              <button disabled={loading} onClick={() => file.current?.click()}>
                Open review
              </button>
              <button className="ar-primary" disabled={!review || loading} onClick={download}>
                Export draft
              </button>
            </>
          )}
        </div>
      </div>
      <p role="status">{notice}</p>
      {!review ? (
        <section className="ar-empty">
          {server ? (
            <p>Load the verified civilian snapshot and saved decisions from the server.</p>
          ) : (
            <>
              <h3>Open an Area 9 review file</h3>
              <p>
                Choose the prepared JSON or an exported draft. The file stays on this device. Export your decisions
                before navigating away or signing out.
              </p>
            </>
          )}
        </section>
      ) : (
        <>
          <div className="ar-stats">
            {['All', ...statuses].map((s) => (
              <button key={s} aria-pressed={filter === s} onClick={() => setFilter(s)}>
                {s === 'All' ? 'All sites' : s === 'Approved' && !server ? 'Approved · draft' : s}
                <strong>{s === 'All' ? rows.length : rows.filter((r) => r.status === s).length}</strong>
              </button>
            ))}
          </div>
          <div className="ar-layout">
            <section className="ar-list">
              <input
                aria-label="Find a site"
                placeholder="Search name, type or ID"
                type="search"
                value={term}
                onChange={(e) => setTerm(e.target.value)}
              />
              <p>
                {sites.length} shown ·{' '}
                {server ? 'Server snapshot' : dirty ? 'Export changes before leaving' : 'Local file'}
              </p>
              <div className="ar-scroll">
                {sites.map((s) => (
                  <button key={s.id} aria-pressed={site?.id === s.id} onClick={() => setId(s.id)}>
                    <bdi>{s.names[0]}</bdi>
                    <small>
                      {s.kind} · {s.id}
                    </small>
                    <span style={{ color: colors[s.status] }}>{s.status}</span>
                    {s.warnings.length > 0 && <span className="ar-warn"> · Check site</span>}
                  </button>
                ))}
              </div>
              {!sites.length && (
                <button
                  onClick={() => {
                    setFilter('All');
                    setTerm('');
                  }}
                >
                  Clear filters
                </button>
              )}
            </section>
            {site && (
              <>
                <section className="ar-geo">
                  <h3 dir="auto">{site.names[0]}</h3>
                  {site.names.slice(1).map((n, i) => (
                    <p key={i} dir="auto">
                      {n}
                    </p>
                  ))}
                  <p>
                    {site.kind} · {site.geometry.type} · Criticality unknown
                  </p>
                  {active && <SiteMap sites={sites} selected={site.id} choose={setId} online={online} />}
                  <label className="ar-online">
                    <input type="checkbox" checked={online} onChange={(e) => setOnline(e.target.checked)} />
                    Load online map tiles from OpenStreetMap
                  </label>
                  <h3>Source &amp; checks</h3>
                  <a href={'https://www.openstreetmap.org/' + site.id} target="_blank" rel="noreferrer">
                    {site.id} ↗
                  </a>{' '}
                  · {new Date(review.asOf).toISOString().slice(0, 10)} · EPSG:4326
                  {site.warnings.map((w, i) => (
                    <p key={i} className="ar-flag">
                      {w}
                    </p>
                  ))}
                  <p dir="auto">{site.note}</p>
                  <details>
                    <summary>Source snapshot SHA-256</summary>
                    <code>{review.snapshot}</code>
                  </details>
                </section>
                <aside>
                  <h3>Review decision</h3>
                  <Decision
                    server={server}
                    busy={loading}
                    key={review.snapshot + site.id + review.history.length}
                    site={site}
                    status={site.status}
                    save={(status, evidence) => {
                      if (server) {
                        if (status !== 'Approved') {
                          const previous = review.history.filter((r) => r.id === site.id).reverse()[0]?.revision ?? 0;
                          void sync({ id: site.id, snapshot: review.snapshot, previous, status, evidence });
                        }
                        return;
                      }
                      setReview({
                        ...review,
                        history: [
                          ...review.history,
                          { id: site.id, status, evidence, reviewer: viewer.label, at: new Date().toISOString() },
                        ],
                      });
                      setDirty(true);
                      setNotice('Draft recorded for ' + site.id + '. Export before leaving.');
                      setFilter('All');
                      setId(site.id);
                    }}
                  />
                  <h3>Review history</h3>
                  {review.history
                    .filter((r) => r.id === site.id)
                    .reverse()
                    .map((r, i) => (
                      <div key={i} className="ar-event">
                        <strong>
                          {r.status} · {server ? 'saved' : 'draft'}
                        </strong>
                        <small>
                          <bdi>{r.reviewer}</bdi> · {new Date(r.at).toLocaleString()}
                        </small>
                        <p dir="auto">{r.evidence}</p>
                      </div>
                    ))}
                  <div className="ar-event">
                    <strong>{site.initial}</strong>
                    <small>Original review</small>
                  </div>
                  <p>
                    {server
                      ? 'Saved entries include the administrator ID and server time.'
                      : 'Export before leaving. Draft history is editable and has no server audit status.'}
                  </p>
                </aside>
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}
