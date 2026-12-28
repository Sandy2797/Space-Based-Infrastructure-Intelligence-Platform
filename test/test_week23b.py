import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from app.main import app
from app.schemas.nbve import NbveInput, RankedAction
from app.services.nbve import evaluate, get_default_config, NbveConfig

client = TestClient(app)
base = dict(confidence=0.9, origin_category="natural", quality_level="good")


def test_effort_all_actions():
    seen = {}
    for fields in [{}, {"asset_criticality": 5, "asset_distance_m": 0},
                   {"confidence": 0.45, "origin_category": "human_made",
                    "change_type": "construction", "permit_status": "no_record"}]:
        response = client.post("/api/v1/nbve/evaluate", json={**base, **fields})
        assert response.status_code == 200
        for action in response.json()["ranked_actions"]:
            seen[action["action"]] = action["effort_level"]
            assert action["effort"] == get_default_config().effort[action["action"]]
            assert "whether the activity is authorized" not in action["reason"]
    assert seen == {"A1":"medium", "A2":"low", "A3":"low", "A4":"high", "A5":"low"}


@pytest.mark.parametrize("value,level", [(0.39,"low"),(0.4,"medium"),(0.7,"high")])
def test_effort_tuning(value, level):
    raw = get_default_config().model_dump()
    raw["effort"]["A3"] = value
    result = evaluate(NbveInput(**base), NbveConfig.model_validate(raw))
    a = next(a for a in result.ranked_actions if a.action == "A3")
    assert (a.effort, a.effort_level) == (value, level)


def test_old_snapshot_and_no_confidence():
    old = RankedAction(action="A3", reason="Legacy", score=0.45)
    assert old.effort is old.effort_level is None
    result = client.post("/api/v1/nbve/evaluate", json={"origin_category":"natural"}).json()
    assert result["missing"] == ["confidence"]
    assert not {"priority","ranked_actions","factors"}.intersection(result)


def test_invalid_config():
    raw = get_default_config().model_dump()
    raw["effort"]["A4"] = 1.1
    with pytest.raises(ValidationError):
        NbveConfig.model_validate(raw)


@pytest.mark.parametrize("distance,impact,flag", [(0,0.2,True),(525,0.1,True),(1000,0.1,False),(None,0.1,False)])
def test_unrated_bounds(distance, impact, flag):
    r = evaluate(NbveInput(**base, asset_distance_m=distance))
    assert r.factors.I == impact and r.unrated_asset_in_range is flag
    assert ("A5" in [a.action for a in r.ranked_actions]) is not flag
    assert ("Asset criticality unknown" in r.flags) is flag
