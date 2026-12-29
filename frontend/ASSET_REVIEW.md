# Area 9 administrator review

Enable this local workflow with an existing FastAPI server on port 8000. Run these commands from the frontend folder in PowerShell.

```powershell
npm ci
$env:BACKEND_URL = "http://127.0.0.1:8000"
$env:VITE_USE_MOCK = "false"
$env:VITE_ASSET_REVIEW = "true"
npm run dev -- --host 127.0.0.1 --open /access
```

Sign in as an administrator and choose **Administration → Asset review → Open review**. Choose the privately supplied Area 9 JSON. Keep the file and exported drafts outside the repository. The tab is disabled by default and hidden in mock mode.

Search by name, type or OSM ID. Select a marker or list entry and use **Zoom to site** to inspect its geometry. The rectangle represents the study area. Site names, warnings and possible duplicates come from the supplied snapshot. Verify the facility identity and project scope independently. Map tiles are optional. Enabling them sends map tile requests to OpenStreetMap, which reveal the viewed area.

Enter evidence or a reason and select **Record draft** before changing sites. Use **Export draft** before leaving the page or signing out. Check that the file downloaded and reopen it with **Open review** to resume. A file contains reviewer labels and evidence. Keep it private.

## Data limits

The area9-review-v1 format stores a source snapshot identifier, timestamp, sites and draft history. Use only prepared civilian files. The browser checks format, IDs, coordinate bounds and ring closure. It cannot authenticate the supplied hash, establish provenance or verify the eligibility of a submitted site. The latest history entry per site sets the displayed status. Drafts are editable and carry no server authority. This workflow leaves criticality unknown and never writes to PostGIS, approves an operational import or changes the case queue.

## Optional database review

Only enable this mode after the backend registry is provisioned and the private snapshot has been configured by the project owner. Set VITE_ASSET_REVIEW_DB=true in addition to the live mode settings above and restart Vite. Choose **Load database review**. Local file upload and draft approval are unavailable in this mode. Only Pending, Held and Excluded decisions can be saved. A database error never falls back to a local save. Copy unsaved evidence before reloading after a conflict. The administrator ID and time come from the server. Reload history to confirm the recorded entry. Operational asset imports remain disabled.
