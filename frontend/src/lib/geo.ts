import type { LonLat } from '../api/types';

/** The backend sends GeoJSON [longitude, latitude]; Leaflet wants [latitude, longitude]. */
export const toLatLng = ([lon, lat]: LonLat): [number, number] => [lat, lon];
