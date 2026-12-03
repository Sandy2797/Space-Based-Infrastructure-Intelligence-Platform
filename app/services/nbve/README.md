# NBVE: Next-Best-Verification Engine

Recommends what an analyst should check next for a detected change. It only recommends:
no legal findings, no dispatching, and a missing permit record means "unverified".

- `engine.py`: `evaluate(NbveInput) -> Recommendation` (pure function, no database)
- `config.json` / `config.py`: every weight and constant, validated on load; all values are provisional
- `app/schemas/nbve.py`: input and output models (same shape as the frontend types)

## Endpoints

- `POST /api/v1/nbve/evaluate`: score any inputs; missing fields are allowed and reported
- `GET /api/v1/detections/{id}/recommendation`: score a stored detection. Today only confidence
  and origin are stored, so everything else is reported as missing until asset, permit,
  evidence and forecast data exist.

## Tuning

Change numbers in `config.json` only. The version string is stored with each result.
Weights must sum to 1; `python -m pytest test/test_nbve_engine.py` checks the rules.
