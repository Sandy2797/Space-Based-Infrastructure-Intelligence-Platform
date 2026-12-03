# Infrastructure Intelligence Platform: frontend

React + TypeScript + Vite + Leaflet. Put this folder at `frontend/` in the repository.

## Run it

    cd frontend
    npm install
    npm run dev        # http://localhost:5173

It starts in **sample-data mode** (no backend needed). To use Sandy's API instead:

    cp .env.example .env     # then set VITE_USE_MOCK=false
    # start the backend on http://localhost:8000; the dev server proxies /api to it

Other scripts: `npm run typecheck`, `npm run build`.

## Structure

- `src/api/types.ts`: types that mirror the Week 3 API contract
- `src/api/client.ts`: API client; also contains the in-memory mock backend
- `src/api/mockData.ts`: five fictional sample cases (same as the Week 2 worked example)
- `src/lib/labels.ts`: display wording (never "violation" or "illegal")
- `src/pages/`: case queue and case detail screens
- `src/components/`: priority/status pills and the two Leaflet maps

## Differences from the Week 3 contract (to confirm with Sandy)

1. A case also carries `point` ([lon, lat]) so the queue map can draw markers without loading every detection.
2. `nearest_asset` also carries `location` ([lon, lat]) so the detail map can draw the distance line.
3. `POST /cases/{id}/decision` is accepted from `ready_for_review` (opening the case is implicit), as well as `in_review` and `awaiting_verification`.
4. In development the Vite proxy removes the need for CORS; a deployed build still needs CORS or a shared origin.

## Not built yet

Login and roles (Seif), the audit history view (Mohamed), the forecast map layer, real image previews.
