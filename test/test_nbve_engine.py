import json
import random

import pytest
from pydantic import ValidationError

from app.schemas.nbve import NbveInput
from app.services.nbve import NbveConfig, evaluate, get_default_config, load_config
from app.services.nbve.config import DEFAULT_CONFIG_PATH

BANNED_WORDS = ("illegal", "violation", "unlawful", "offence", "offense")

C1 = dict(confidence=0.92, origin_category="human_made", quality_level="good",
          change_type="construction", area_m2=1500, asset_criticality=5,
          asset_distance_m=80, permit_status="no_record", forecast_risk=0.6)
C2 = dict(confidence=0.70, origin_category="human_made", quality_level="poor",
          change_type="construction", area_m2=600, asset_criticality=3,
          asset_distance_m=300, permit_status="insufficient_data")
C3 = dict(confidence=0.88, origin_category="natural", quality_level="good",
          change_type="land_disturbance", area_m2=4000, forecast_risk=0.3)
C4 = dict(confidence=0.78, origin_category="uncertain", quality_level="fair",
          change_type="other", area_m2=900, asset_criticality=5,
          asset_distance_m=40, forecast_risk=0.8)
C5 = dict(origin_category="human_made", quality_level="good", change_type="construction")


def run(**kw):
    return evaluate(NbveInput(**kw))


def actions(result):
    return [a.action for a in result.ranked_actions]


def scores(result):
    return {a.action: a.score for a in result.ranked_actions}


# ---------- worked examples from the Week 2 specification ----------

def test_c1_asks_for_permit_information_first():
    r = run(**C1)
    assert r.status == "ready_for_review"
    assert r.priority.band == "high"
    assert r.priority.score == pytest.approx(0.84, abs=0.01)
    assert actions(r) == ["A2", "A4", "A3"]
    assert scores(r)["A2"] == pytest.approx(0.90, abs=0.01)
    assert r.permit_status == "no_record"


def test_c2_asks_for_better_imagery_and_is_a_close_call():
    r = run(**C2)
    assert r.priority.band == "medium"
    assert actions(r) == ["A1", "A5", "A2", "A3"]
    assert "A4" not in actions(r)  # evidence too weak for a site visit
    assert r.close_call is True
    assert "No forecast context" in r.flags


def test_c3_natural_change_far_from_assets_is_monitored():
    r = run(**C3)
    assert r.priority.band == "low"
    assert actions(r)[0] == "A5"
    assert "A2" not in actions(r)  # permit check does not apply to natural change
    assert r.permit_status == "not_applicable"
    assert "No asset data" in r.flags

def test_missing_asset_data_flag_appears_only_once():
    r = run(
        confidence=0.8,
        origin_category="natural",
        quality_level="good",
    )

    assert r.flags.count("No asset data") == 1
    assert r.factors.I == pytest.approx(
        get_default_config().no_asset_impact
    )

def test_c4_uncertain_origin_next_to_critical_asset_is_high_priority():
    r = run(**C4)
    assert r.priority.band == "high"
    assert actions(r) == ["A1", "A3", "A4"]
    assert r.factors.R == pytest.approx(0.3)


def test_c5_missing_confidence_is_not_ranked():
    r = run(**C5)
    assert r.status == "needs_more_information"
    assert r.missing == ["confidence"]


def test_both_required_inputs_missing_are_listed():
    r = run()
    assert r.status == "needs_more_information"
    assert r.missing == ["confidence", "origin_category"]


# ---------- feasibility gates ----------

def test_a1_not_offered_when_evidence_is_strong():
    assert "A1" not in actions(run(**C1))


def test_a2_requires_human_made_construction_or_demolition_with_unsettled_permit():
    assert "A2" in actions(run(**{**C1, "permit_status": "mismatch"}))
    assert "A2" not in actions(run(**{**C1, "permit_status": "matched"}))
    assert "A2" not in actions(run(**{**C1, "change_type": "other"}))
    assert "A2" not in actions(run(**{**C1, "origin_category": "natural"}))


def test_a4_requires_strong_enough_evidence_and_meaningful_impact():
    assert "A4" in actions(run(**C1))
    assert "A4" not in actions(run(**{**C1, "quality_level": "poor"}))
    assert "A4" not in actions(run(**{**C1, "asset_distance_m": 900, "asset_criticality": 2}))


def test_a5_requires_low_impact_and_no_strong_permit_concern():
    assert "A5" not in actions(run(**C1))
    assert "A5" in actions(run(**C3))


def test_desk_review_is_always_available():
    for case in (C1, C2, C3, C4):
        assert "A3" in actions(run(**case))


# ---------- missing data is flagged, never silently invented ----------

def test_unknown_quality_is_neutral_and_flagged():
    r = run(confidence=0.8, origin_category="natural")
    assert r.factors.E == pytest.approx(0.4)
    assert "Evidence quality unknown" in r.flags
    assert "No asset data" in r.flags
    assert "No forecast context" in r.flags
    assert "Change size unknown" in r.flags


def test_permit_not_yet_checked_is_treated_as_insufficient_data_and_flagged():
    r = run(**{**C1, "permit_status": None})
    assert r.permit_status == "insufficient_data"
    assert "Permit status not yet checked" in r.flags


def test_asset_beyond_range_is_flagged_and_uses_floor_impact():
    r = run(**{**C1, "asset_distance_m": 1500})
    assert r.factors.I == pytest.approx(get_default_config().no_asset_impact)
    assert "No asset within range" in r.flags


# ---------- behaviour ----------

def test_higher_criticality_raises_priority():
    low = run(**{**C1, "asset_criticality": 3})
    high = run(**{**C1, "asset_criticality": 5})
    assert high.priority.score > low.priority.score


def test_closer_asset_means_more_impact():
    near = run(**{**C1, "asset_distance_m": 100})
    far = run(**{**C1, "asset_distance_m": 600})
    assert near.factors.I > far.factors.I


def test_proximity_is_full_within_near_distance():
    assert run(**{**C1, "asset_distance_m": 10}).factors.I == pytest.approx(1.0)


def test_result_is_deterministic():
    assert run(**C1) == run(**C1)


def test_wording_never_implies_a_legal_finding():
    for case in (C1, C2, C3, C4, {**C1, "permit_status": "mismatch"}):
        r = run(**case)
        text = " ".join([a.reason for a in r.ranked_actions] + r.flags).lower()
        assert not any(word in text for word in BANNED_WORDS)


def test_random_inputs_always_give_valid_output():
    rng = random.Random(42)
    pick = lambda options: rng.choice(options)
    for _ in range(500):
        r = run(
            confidence=rng.random(),
            origin_category=pick(["human_made", "natural", "uncertain"]),
            quality_level=pick(["good", "fair", "poor", "unknown", None]),
            change_type=pick(["construction", "demolition", "land_disturbance", "other", None]),
            area_m2=pick([None, rng.uniform(0, 8000)]),
            asset_criticality=pick([None, rng.randint(1, 5)]),
            asset_distance_m=pick([None, rng.uniform(0, 2000)]),
            permit_status=pick([None, "matched", "mismatch", "no_record", "insufficient_data"]),
            forecast_risk=pick([None, rng.random()]),
        )
        assert r.status == "ready_for_review"
        assert 0 <= r.priority.score <= 1
        assert "A3" in actions(r)
        ranked = [a.score for a in r.ranked_actions]
        assert ranked == sorted(ranked, reverse=True)
        assert all(a.reason for a in r.ranked_actions)


# ---------- configuration ----------

def test_default_config_loads_and_is_versioned():
    cfg = get_default_config()
    assert cfg.version.startswith("nbve-")
    assert run(**C1).engine_version == cfg.version


def test_config_change_changes_scores_without_code_change():
    base = json.loads(DEFAULT_CONFIG_PATH.read_text())
    harsher = NbveConfig.model_validate({**base, "effort_penalty": 0.9, "version": "test"})
    a = scores(run(**C1))
    b = {x.action: x.score for x in evaluate(NbveInput(**C1), harsher).ranked_actions}
    assert b["A4"] < a["A4"]


def test_invalid_weights_are_rejected():
    base = json.loads(DEFAULT_CONFIG_PATH.read_text())
    base["priority_weights"]["impact"] = 0.9
    with pytest.raises(ValidationError):
        NbveConfig.model_validate(base)


def test_effort_must_cover_all_actions():
    base = json.loads(DEFAULT_CONFIG_PATH.read_text())
    del base["effort"]["A5"]
    with pytest.raises(ValidationError):
        NbveConfig.model_validate(base)


def test_load_config_from_path(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(DEFAULT_CONFIG_PATH.read_text())
    assert load_config(path).version == get_default_config().version


def test_input_validation_rejects_out_of_range_values():
    with pytest.raises(ValidationError):
        NbveInput(confidence=1.5)
    with pytest.raises(ValidationError):
        NbveInput(asset_criticality=9)
