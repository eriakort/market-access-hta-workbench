"""Guest-mode isolation: no Supabase account or persistence is used."""
import streamlit as st

from ma import account_data
from ma.auth import initialise_guest_session


def test_guest_initialisation_creates_session_only_progress():
    st.session_state.clear()
    initialise_guest_session()

    assert st.session_state["ma_guest_mode"] is True
    assert st.session_state["ma_data_owner"] == "guest"
    assert st.session_state["persistent_progress"]["training"] == set()
    assert st.session_state["academy_completed"] == set()
    assert st.session_state["heor_project_workspaces"] == {}
    assert "ma_auth_session" not in st.session_state


def test_guest_account_data_never_calls_supabase(monkeypatch):
    st.session_state.clear()
    st.session_state["ma_guest_mode"] = True

    def unexpected_request(*args, **kwargs):
        raise AssertionError("Guest mode must not make Supabase requests.")

    monkeypatch.setattr(account_data, "rest_request", unexpected_request)
    progress = account_data.load_user_progress()
    assert progress["training"] == set()
    assert account_data.load_project_workspaces() == {}

    account_data.save_user_progress(progress)
    account_data.save_project_workspace({"project_name": "Guest draft"})
