
"""Next-Best-Verification Engine.

Pure functions, no database access. The engine only recommends: it never makes a legal
finding, never dispatches an inspection, and treats a missing permit record as
"unverified", never as proof of anything. See the Week 2 scoring specification.
"""


from app.schemas.nbve import (
    Factors,
    NbveInput,
    NeedsInfoRecommendation,
    Priority,
    RankedAction,
    ReadyRecommendation,
    Recommendation,
)
from app.services.nbve.config import NbveConfig, get_default_config

PERMIT_CHANGE_TYPES = ("construction", "demolition")


def _upper_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def _reason(
    action: str,
    *,
    E: float,
    I: float,
    R: float,
    band: str,
    status: str,
    quality: str,
    origin: str,
) -> str:
    if action == "A1":
        causes = []

        if quality == "poor":
            causes.append("image quality is weak")
        elif quality == "unknown":
            causes.append("image quality is unknown")

        if origin == "uncertain":
            causes.append("the origin is uncertain")

        if not causes:
            causes.append("the evidence is not yet strong")

        return (
            _upper_first(" and ".join(causes))
            + "; a clearer image should reduce the uncertainty "
            "before anything costlier."
        )

    if action == "A2":
        base = {
            "no_record": (
                "The search found no record. Ask the issuing authority "
                "whether a matching permit record exists."
            ),
            "insufficient_data": (
                "The available data is incomplete. Request records to check "
                "whether a matching permit record exists."
            ),
            "mismatch": (
                "Check the activity and dates against the permit record."
            ),
        }[status]

        return base + (
            " The evidence is weak, so a permit check may be premature."
            if E < 0.5
            else ""
        )

    if action == "A3":
        if band == "low":
            return "Nothing urgent for an analyst to confirm."

        if E < 0.4:
            return "There is little to review in a weak image."

        return "An analyst can review the existing evidence at low cost."

    if action == "A4":
        level = "high" if I >= 0.7 else "moderate"

        return (
            f"Impact on a nearby asset is {level} and the evidence is "
            "strong enough to consider a site visit, but it is the "
            "most costly option."
        )

    # A5
    return (
        "Impact is low and there is no permit concern, so waiting "
        "for the next pass is reasonable."
        if R == 0
        else
        "Impact is low and the permit concern is limited, so waiting "
        "for the next pass is reasonable."
    )


def impact_bound(criticality: int | None, distance: float, cfg: NbveConfig) -> float:
    """Lower bound on impact using the minimum valid rating when unknown."""
    proximity = max(0.0, min(1.0, (cfg.far_m - distance) / (cfg.far_m - cfg.near_m)))
    return (1 if criticality is None else criticality) / 5 * proximity


def evaluate(
    data: NbveInput,
    config: NbveConfig | None = None,
    *, unrated_nearby: bool = False,
) -> Recommendation:
    cfg = config or get_default_config()

    missing = [
        field
        for field in ("confidence", "origin_category")
        if getattr(data, field) is None
    ]

    if missing:
        return NeedsInfoRecommendation(
            engine_version=cfg.version,
            missing=missing,
        )

    flags: list[str] = []
    origin = data.origin_category

    assert data.confidence is not None
    assert origin is not None

    # Evidence strength and uncertainty
    quality = data.quality_level or "unknown"

    if quality == "unknown":
        flags.append("Evidence quality unknown")

    E = data.confidence * cfg.quality_factor[quality]
    U = 1 - E

    if origin == "uncertain":
        U = min(1.0, U + cfg.uncertain_origin_penalty)

    # Urgency
    if data.area_m2 is None:
        area = cfg.missing_area
        flags.append("Change size unknown")
    else:
        area = min(1.0, data.area_m2 / cfg.area_cap_m2)

    if data.forecast_risk is None:
        Ur = area
        flags.append("No forecast context")
    else:
        Ur = (
            cfg.urgency_weights.area * area
            + cfg.urgency_weights.forecast * data.forecast_risk
        )

    # Infrastructure impact
    if data.asset_context_status == "no_assets":
        I = cfg.no_asset_impact
        flags.append("No assets registered in monitoring area")

    elif data.asset_distance_m is None:
        I = cfg.no_asset_impact
        if "No asset data" not in flags:
            flags.append("No asset data")

    elif data.asset_distance_m >= cfg.far_m:
        I = cfg.no_asset_impact
        flags.append("No asset within range")

    else:
        unrated_nearby = unrated_nearby or data.asset_criticality is None
        I = max(cfg.no_asset_impact, impact_bound(data.asset_criticality, data.asset_distance_m, cfg))

    if unrated_nearby:
        flags.append("Asset criticality unknown")
        flags.append("Impact is a lower bound. Verify nearby asset importance before deferring review.")

    # Permit applicability and review need
    permit_applicability_unknown = (
        origin == "human_made"
        and data.change_type is None
    )

    permit_applies = (
        origin == "human_made"
        and data.change_type in PERMIT_CHANGE_TYPES
    )

    if permit_applicability_unknown:
        status = "insufficient_data"
        R = cfg.permit_need["insufficient_data"]

        flags.append(
            "Change type unknown; permit applicability not established"
        )

    elif permit_applies:
        status = data.permit_status or "insufficient_data"

        if data.permit_status is None:
            flags.append("Permit status not yet checked")

        R = cfg.permit_need[status]

    else:
        status = "not_applicable"

        R = (
            cfg.uncertain_origin_permit_need
            if origin == "uncertain"
            else 0.0
        )

    # Case priority
    pw = cfg.priority_weights

    P = (
        pw.impact * I
        + pw.permit * R
        + pw.urgency * Ur
        + pw.evidence * E
    )

    band = (
        "high"
        if P >= cfg.band_high
        else "medium"
        if P >= cfg.band_medium
        else "low"
    )

    # Feasible actions and their fit
    fit: dict[str, float] = {}

    if E < 0.7:
        fit["A1"] = U

    if (
        permit_applies
        and status in ("no_record", "insufficient_data", "mismatch")
    ):
        base = 1.0 if status in ("no_record", "insufficient_data") else 0.5
        fit["A2"] = base * (0.5 + 0.5 * E)

    fit["A3"] = (0.3 + 0.5 * E) * (0.5 + 0.5 * P)

    if E >= 0.5 and I >= 0.4:
        fit["A4"] = (E + I + R) / 3

    # Do not recommend waiting for the next satellite pass when
    # permit applicability is still unknown.
    if (
        I < 0.5
        and R < 0.7
        and not unrated_nearby
        and not permit_applicability_unknown
    ):
        fit["A5"] = 1 - P

    lam = cfg.effort_penalty * (
        1 - cfg.urgency_relief * Ur
    )

    scored = sorted(
        (
            (action, score - lam * cfg.effort[action])
            for action, score in fit.items()
        ),
        key=lambda item: (-item[1], item[0]),
    )

    close_call = (
        len(scored) > 1
        and scored[0][1] - scored[1][1] < cfg.close_call_margin
    )

    ranked = [
        RankedAction(
            action=action,
            score=round(score, 3),
            effort=cfg.effort[action],
            effort_level=(
                "high" if cfg.effort[action] >= cfg.effort_high
                else "medium" if cfg.effort[action] >= cfg.effort_medium
                else "low"
            ),
            reason="Ask an analyst to verify nearby asset importance."
            if action == "A3" and unrated_nearby else _reason(
                action,
                E=E,
                I=I,
                R=R,
                band=band,
                status=status,
                quality=quality,
                origin=origin,
            ),
        )
        for action, score in scored
    ]

    return ReadyRecommendation(
        engine_version=cfg.version,
        priority=Priority(
            score=round(P, 3),
            band=band,
        ),
        factors=Factors(
            E=round(E, 3),
            U=round(U, 3),
            I=round(I, 3),
            R=round(R, 3),
            Ur=round(Ur, 3),
        ),
        permit_status=status,
        ranked_actions=ranked,
        close_call=close_call,
        flags=flags,
        unrated_asset_in_range=unrated_nearby,
    )
