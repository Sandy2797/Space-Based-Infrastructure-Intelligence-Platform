import { useEffect, useRef, useState } from 'react';
import { getImage, getPreview } from '../api/client';
import type { SatelliteImage, Side } from '../api/types';
import { fmtDate } from '../lib/labels';

export default function SatelliteEvidence({ caseId, side, imageId }: { caseId: string; side: Side; imageId: number }) {
  const label = side === 'before' ? 'Before' : 'After';
  const [image, setImage] = useState<SatelliteImage | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [zoom, setZoom] = useState(1);
  const modal = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const abort = new AbortController();
    let url = '';
    setFailed(false);
    setSrc(null);
    getImage(imageId)
      .then((i) => {
        if (!abort.signal.aborted) setImage(i);
      })
      .catch(() => {});
    getPreview(caseId, side, abort.signal)
      .then((blob) => {
        if (abort.signal.aborted) return;
        url = URL.createObjectURL(blob);
        setSrc(url);
      })
      .catch(() => {
        if (!abort.signal.aborted) setFailed(true);
      });
    return () => {
      abort.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [caseId, side, imageId, attempt]);
  return (
    <figure className="sat-image">
      <figcaption>
        <strong>{label}</strong>
        {image && <time dateTime={image.acquired_at}>{fmtDate(image.acquired_at)}</time>}
      </figcaption>
      <div className="sat-frame">
        {failed ? (
          <div className="sat-empty">
            <svg
              width="30"
              height="30"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              aria-hidden="true"
            >
              <path d="M4 4h16v16H4zM4 17l5-6 4 4 3-3 4 5" />
              <circle cx="15" cy="8" r="1.5" />
            </svg>
            <span>Picture not available</span>
            <button
              className="no-print"
              type="button"
              aria-label={'Retry ' + side + ' preview'}
              onClick={() => setAttempt((n) => n + 1)}
            >
              Retry
            </button>
          </div>
        ) : src ? (
          <>
            <img src={src} alt={label + ' satellite image'} onError={() => setFailed(true)} />
            <button
              type="button"
              className="sat-expand no-print"
              aria-label={'Enlarge ' + side + ' preview'}
              onClick={() => {
                setZoom(1);
                modal.current?.showModal();
              }}
            >
              ⛶ Enlarge
            </button>
          </>
        ) : (
          <span role="status">Loading preview…</span>
        )}
      </div>
      {image && (
        <div className="sat-meta">
          <span>{image.provider}</span>
          <span>
            {image.width} × {image.height} px
          </span>
        </div>
      )}
      {src && !failed && (
        <dialog className="sat-dialog no-print" ref={modal} aria-label={label + ' image viewer'}>
          <div className="sat-toolbar">
            <strong>
              {label} {image && fmtDate(image.acquired_at)}
            </strong>
            <button aria-label="Zoom out" disabled={zoom === 1} onClick={() => setZoom(zoom - 1)}>
              −
            </button>
            <span aria-live="polite">{zoom}×</span>
            <button aria-label="Zoom in" disabled={zoom === 4} onClick={() => setZoom(zoom + 1)}>
              +
            </button>
            <button onClick={() => modal.current?.close()}>Close</button>
          </div>
          <div className="sat-scroll" tabIndex={0}>
            <img
              src={src}
              alt={label + ' satellite preview'}
              style={{ width: zoom * 100 + '%', height: zoom * 100 + '%' }}
            />
          </div>
        </dialog>
      )}
    </figure>
  );
}
