# Infrastructure Intelligence Platform: dashboard

React + TypeScript + Vite + Leaflet. This folder goes at `frontend/` in the repository.

## Run it (sample data, no backend needed)

1. Install Node.js (LTS) from https://nodejs.org.
2. Open a terminal **in this folder** (the one that contains `package.json`).
   On Windows: open the folder, click the address bar, type `cmd`, press Enter.
3. `npm install`
4. `npm run dev`
5. Open http://localhost:5173 and leave the terminal open.

Do not open `index.html` by double-clicking it: the page stays blank.
In PowerShell, "running scripts is disabled" means: use Command Prompt (`cmd`) instead.

## Run it against the backend

Tested against the branch `docs/backend-database-architecture` (commit ce8b492).

1. Start the backend on port 8000, with its database and `SECURITY_JWT_SECRET` set.
2. In this folder, copy `.env.example` to `.env` and set `VITE_USE_MOCK=false`.
3. `npm run dev` (restart it after any change to `.env`), then sign in with a backend account.

The dev server forwards `/api` to `http://127.0.0.1:8000`; set `BACKEND_URL` to use another address.
A deployed build needs its origin listed in the backend's `DASHBOARD_ORIGINS`.

Accounts must exist with `status = active`. Cases are created when detections are posted.

## Who can do what (enforced by the backend)

| | Admin | Analyst | Reviewer |
|---|---|---|---|
| See cases | all | granted monitoring areas only | assigned to them only |
| Assign a reviewer | yes | no | no |
| Record a decision | yes | no | yes |
| Recompute | yes | yes | no |
| History | yes | no | yes |

An admin grants an analyst an area with `PATCH /api/v1/monitoring-areas/{area_id}/access/{user_id}`
and the body `{"active": true}`. Admins can do this on the Access page.

In sample-data mode a **Viewing as** switch imitates these roles. It does not imitate area grants.

## Waiting on the backend

- Before/after pictures: loaded from `GET /cases/{case_id}/images/{before|after}/preview` (PNG, proposed by the
  backend, not built yet). Until then the page shows "Picture not available".
- Analyst access works by user ID. A way to list analysts and their current areas would replace typing the ID.
- Permit comparison shows status, record reference and check date. The record's location, activity and dates
  are not in the API.
- Alerts are on screen only. There is no notification service.

`/monitoring-areas`, `/infrastructure-assets`, `/detections` and `/images` currently answer without a login,
which the backend team should review. The map date filter uses the observation date (UTC).

## Pages

| Address | Page | What it shows |
|---|---|---|
| `/` | Overview | counts by priority, status and permit status; top open cases |
| `/cases` | Case queue | filters, priority table, small map |
| `/cases/:id` | Case detail | evidence, location, recommendation, assignment, decision, history |
| `/map` | Monitoring map | cases, area boundaries, assets, legend, date filter |
| `/access` | Analyst access | admin grants or removes an area by analyst user ID |
| `/history` | Historical cases | confirmed, dismissed and closed cases |

## Checks

    npm test        # unit and page tests (sample data)
    npm run lint
    npm run build

## Structure

`src/api/` client (`live.ts` backend calls, `mock.ts` sample backend), types and sample data; `src/pages/` screens; `src/components/` maps and pills;
`src/viewer.tsx` sign-in and current user; `src/lib/labels.ts` wording.
