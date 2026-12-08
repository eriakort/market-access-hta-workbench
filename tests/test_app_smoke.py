"""Smoke test: every module in the sidebar renders without an exception."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def module_names():
    at = AppTest.from_file(APP, default_timeout=60).run()
    return list(at.sidebar.radio[0].options)


@pytest.mark.parametrize("module", module_names())
def test_module_renders(module):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    at.sidebar.radio[0].set_value(module).run()
    assert not at.exception, [e.message for e in at.exception]


def test_bim_applies_discount_once():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.radio[0].set_value("📊 BIM Simulator").run()
    metrics = {m.label: m.value for m in at.metric}
    # England default: list 2,500 GBP, 25% discount -> 1,875 net
    assert metrics["Net price per patient-year"] == "1,875 GBP"
