import json
import pytest
from ma.model_workspaces import (
    export_workspace, import_workspace, new_workspace, validate_workspace,
)

def test_workspace_round_trip_and_metadata():
    item = new_workspace("cost_effectiveness", "Base case", {"horizon": 20, "rate": 0.035},
                         "Lifetime horizon", "Trial publication")
    restored = import_workspace(export_workspace(item), "cost_effectiveness")
    assert restored["workspace_id"] == item["workspace_id"]
    assert restored["inputs"] == item["inputs"]
    assert restored["assumptions"] == "Lifetime horizon"

def test_rejects_wrong_module_and_unknown_schema():
    item = new_workspace("markov", "Markov", {"cycles": 10})
    with pytest.raises(ValueError):
        validate_workspace(item, "budget_impact")
    item["schema_version"] = 99
    with pytest.raises(ValueError):
        validate_workspace(item)

def test_rejects_nan_and_invalid_name():
    item = new_workspace("psa", "PSA", {"n": 100})
    item["inputs"]["bad"] = float("nan")
    with pytest.raises(ValueError):
        validate_workspace(item)
    item["inputs"] = {"n": 100}
    item["name"] = ""
    with pytest.raises(ValueError):
        validate_workspace(item)

def test_import_size_and_malformed_json():
    with pytest.raises((ValueError, json.JSONDecodeError)):
        import_workspace("{")
    with pytest.raises(ValueError):
        import_workspace(b"x" * 600000)


def test_partitioned_survival_workspace_type_is_supported():
    item = new_workspace("partitioned_survival", "Oncology base case", {
        "os_family": "weibull", "os_scale": 8.5, "psa_seed": 2026,
    })
    restored = import_workspace(export_workspace(item), "partitioned_survival")
    assert restored["model_type"] == "partitioned_survival"
    assert restored["inputs"]["os_family"] == "weibull"
