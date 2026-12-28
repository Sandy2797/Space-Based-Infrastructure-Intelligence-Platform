# Week 23B • Recommendation API and reviewer handoff

Review proposal for nbve-0.2-preview. The pilot release and shared backend are unchanged.

## Dashboard contract

Read `recommendation.ranked_actions[].effort_level` from new ready recommendations. Show the supplied label beside the action. The raw `effort` is the normalized coefficient used before urgency relief. It does not represent a duration, a probability or the final score. Zero is a valid value. Hide the label when absent or null on older recommendations. Never infer it from the action ID.

| Action | Current effort | Label |
| --- | ---: | --- |
| A1 | 0.5 | medium |
| A2 | 0.3 | low |
| A3 | 0.2 | low |
| A4 | 1.0 | high |
| A5 | 0.0 | low |

Provisional cutoffs are 0.4 inclusive for medium and 0.7 inclusive for high. Both live in config.json. The ranking penalty retains the original numeric effort.

When `missing` includes `confidence`, offer analyst review or additional imagery as unscored guidance. No priority or ranked actions are returned. When it includes `current_permit_verification`, show “Permit result needs to be re-checked”. A missing permit match cannot establish illegality. Previously stored snapshots retain their original text until recomputation.

## Unrated asset policy for review

When `unrated_asset_in_range` is true, show “Nearby asset importance needs verification. Priority uses a lower bound.” The flag covers any unrated asset in range, even when a different asset is selected. Preserve null criticality. Missing flags on historical records mean unknown. Continue showing the separate no-assets, unavailable-data and out-of-range flags.

The selector compares distance-adjusted impact using the lowest permitted criticality for an unrated asset. The engine then applies the configured 0.1 floor. Within 50 m the minimum is 0.2, raising the raw priority by 0.04 relative to an empty area when all other inputs are equal. At 525 m the minimum reaches the floor. At 1,000 m the asset is out of range. Waiting for the next pass (A5) is withheld while any nearby asset needs a rating. The actual rating may be higher, so verify it before relying on the ordering. This policy needs review against labelled cases before release.
