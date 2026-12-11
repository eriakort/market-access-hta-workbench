"""Shared fixtures for Streamlit tests that run behind the production auth gate."""
from pathlib import Path
import sys

import pytest
import streamlit as st

# Pytest may import this conftest before adding the repository root to sys.path.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def authenticated_test_session(monkeypatch):
    """Provide an isolated fake account to every AppTest execution."""
    from ma.progress import empty_progress

    def fake_authenticated_user():
        progress = empty_progress()
        user_id = "00000000-0000-0000-0000-000000000001"
        st.session_state["ma_data_owner"] = user_id
        st.session_state["persistent_progress"] = progress
        st.session_state["academy_completed"] = set()
        st.session_state["heor_project_workspaces"] = {}
        st.session_state["heor_project_workspaces_saved"] = {}
        return {"id": user_id, "email": "tests@example.test"}

    monkeypatch.setattr(
        "ma.auth.require_authenticated_user", fake_authenticated_user
    )
