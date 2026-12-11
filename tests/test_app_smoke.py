"""Smoke test: every module in the sidebar renders without an exception."""
import sys
from pathlib import Path

import streamlit as st

import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import app, navigate  # noqa: E402
from ma.progress import empty_progress  # noqa: E402


@pytest.fixture(autouse=True)
def authenticated_test_session(monkeypatch):
    """Use a deterministic fake account; production auth remains enforced."""
    def fake_authenticated_user():
        progress = empty_progress()
        progress["training"] = set()
        progress["entry"] = set()
        progress["academy_completed"] = set()
        st.session_state["ma_data_owner"] = "00000000-0000-0000-0000-000000000001"
        st.session_state["persistent_progress"] = progress
        st.session_state["academy_completed"] = set()
        st.session_state["heor_project_workspaces"] = {}
        st.session_state["heor_project_workspaces_saved"] = {}
        return {"id": st.session_state["ma_data_owner"], "email": "smoke@example.test"}

    monkeypatch.setattr("ma.auth.require_authenticated_user", fake_authenticated_user)

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_sidebar_lists_every_module_once():
    at = AppTest.from_file(APP, default_timeout=60).run()
    labels = [b.label for b in at.sidebar.button if b.key and b.key.startswith("nav_")]
    assert labels == list(app.MODULES.values())
    assert [e.label for e in at.sidebar.expander][:len(app.MODULE_GROUPS)] == [g for g, _ in app.MODULE_GROUPS]


def test_current_page_is_highlighted_and_its_group_open():
    at = AppTest.from_file(APP, default_timeout=60).run()
    navigate(at, "jca")
    current = [b.key for b in at.sidebar.button if b.key and b.key.startswith("nav_") and b.proto.type == "primary"]
    assert current == ["nav_jca"]


@pytest.mark.parametrize("module", list(app.MODULES))
def test_module_renders(module):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    navigate(at, module)
    assert not at.exception, [e.message for e in at.exception]


def test_home_buttons_navigate():
    at = AppTest.from_file(APP, default_timeout=60).run()
    next(b for b in at.button if b.label == "Open HTA comparator").click().run()
    assert at.session_state["nav"] == "hta"
    assert not at.exception


def test_bim_applies_discount_once():
    at = AppTest.from_file(APP, default_timeout=60).run()
    navigate(at, "bim")
    metrics = {m.label: m.value for m in at.metric}
    # England default: list 2,500 GBP, 25% discount -> 1,875 net
    assert metrics["Net price per patient-year"] == "1,875 GBP"



# --- page survives a browser refresh (kept in the URL as ?page=<key>) ---------
def test_url_opens_the_page_it_names():
    at = AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = "cem"
    at.run()
    assert not at.exception
    assert at.session_state["nav"] == "cem"


def test_navigating_writes_the_page_to_the_url():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert at.query_params["page"] == ["home"] or at.query_params["page"] == "home"
    navigate(at, "jca")
    assert at.query_params["page"] in ("jca", ["jca"])


def test_unknown_page_in_url_falls_back_to_home():
    at = AppTest.from_file(APP, default_timeout=60)
    at.query_params["page"] = "not-a-page"
    at.run()
    assert not at.exception
    assert at.session_state["nav"] == "home"
    assert at.query_params["page"] in ("home", ["home"])
