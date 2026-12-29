import type { Detection } from '../api/types';
import { pct } from './labels';

type Forecast = NonNullable<Detection['forecast']>;

export const forecastText = (f: Forecast) =>
  `${pct(f.risk)} risk over ${f.window_days} days (uncertainty ${pct(f.uncertainty)}). This is an estimate.${f.model_version ? ` Model · ${f.model_version}` : ''}`;

export const forecastsById = (detections: Detection[]) =>
  Object.fromEntries(detections.flatMap((d) => (d.forecast ? [[d.id, d.forecast]] : [])));
