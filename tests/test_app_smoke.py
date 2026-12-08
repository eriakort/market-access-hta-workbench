"""Smoke test: every module in the sidebar renders without an exception."""
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import app  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_sidebar_lists_every_module_once():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert list(at.sidebar.radio[0].options) == list(app.MODULES.values())


@pytest.mark.parametrize("module", list(app.MODULES))
def test_module_renders(module):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    at.sidebar.radio[0].set_value(module).run()
    assert not at.exception, [e.message for e in at.exception]


def test_home_buttons_navigate():
    at = AppTest.from_file(APP, default_timeout=60).run()
    next(b for b in at.button if b.label == "Open HTA comparator").click().run()
    assert at.sidebar.radio[0].value == "hta"
    assert not at.exception


def test_bim_applies_discount_once():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.radio[0].set_value("bim").run()
    metrics = {m.label: m.value for m in at.metric}
    # England default: list 2,500 GBP, 25% discount -> 1,875 net
    assert metrics["Net price per patient-year"] == "1,875 GBP"
