# Dashboard browser access

Leave `DASHBOARD_ORIGINS` unset for same-origin use. For a separate dashboard, ask Rana for the exact value of `window.location.origin` from the dashboard page. Configure the API process and restart it after any change.

## Local example

These ports are examples. Use only the actual dashboard origins in each environment. The API URL belongs in the frontend configuration.

```powershell
$env:DASHBOARD_ORIGINS = "http://localhost:5173"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Set the existing JWT signing secret privately before testing login. Keep credentials and real data outside the repository. After stopping the API, remove the temporary shell setting with `Remove-Item Env:DASHBOARD_ORIGINS`.

## Configuration

- Enter comma-separated HTTP or HTTPS origins with no URL paths, credentials, query strings, fragments or wildcards. Empty entries in a populated list fail startup. An empty setting installs no CORS middleware.
- Scheme, host and port must match. Localhost and 127.0.0.1 are separate hosts. Use HTTPS for deployed dashboards and keep development URLs out of the deployed list.
- Browser requests use GET, POST or PATCH. Use JSON and supply the bearer token in the Authorization header on protected routes. Omit cookies. Preflight OPTIONS requests are handled by the middleware.
- CORS controls whether browser scripts can read responses. Keep the existing authentication and case permissions in place. This configuration applies to the whole API.

## Browser acceptance checks

1. On the configured dashboard, check that GET /health is readable. An unauthenticated GET /api/v1/cases should return a readable 401.
2. Sign in using the approved test account through POST /api/v1/auth/login. Confirm GET /api/v1/auth/me and GET /api/v1/cases return 200 with the token.
3. As an admin, assign a synthetic case with PATCH /api/v1/cases/{id}/assignment. Check that the preflight allows the exact dashboard origin, Authorization and Content-Type. Verify the assigned reviewer sees the case and the previous reviewer gets 404.
4. From a different unlisted port, confirm the browser denies access to the response. Record only origins, response codes and synthetic case IDs. Never share a token or a raw network export.

Run the automated checks with `python -m pytest test/test_dashboard_cors.py -q`. For middleware details see [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/).
