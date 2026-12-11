"""Shared fixtures for Streamlit tests that run behind the production auth gate."""
import streamlit as st
import pytest

from ma.progress import empty_progress


@pytest.fixture(autouse=True)
def authenticated_test_session(monkeypatch):
    """Provide an isolated fake account to every AppTest execution."""

    def fake_authenticated_user():
        progress = empty_progress()
        progress["training"] = set()
        progress["entry"] = set()
        progress["academy_completed"] = set()
        user_id = "00000000-0000-0000-0000-000000000001"
        st.session_state["ma_data_owner"] = user_id
        st.session_state["persistent_progress"] = progress
        st.session_state["academy_completed"] = set()
        st.session_state["heor_project_workspaces"] = {}
        st.session_state["heor_project_workspaces_saved"] = {}
        return {"id": user_id, "email": "tests@example.test"}

    monkeypatch.setattr("ma.auth.require_authenticated_user", fake_authenticated_user)
