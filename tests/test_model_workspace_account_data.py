import streamlit as st
from ma import account_data

def test_guest_model_workspace_crud_is_session_only(monkeypatch):
    st.session_state.clear()
    st.session_state["ma_guest_mode"] = True
    monkeypatch.setattr(account_data, "rest_request",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("Supabase must not be called")))
    from ma.model_workspaces import new_workspace
    item = new_workspace("budget_impact", "BIM", {"lives": 1000})
    account_data.save_model_workspace(item)
    assert account_data.load_model_workspaces("budget_impact")[0]["workspace_id"] == item["workspace_id"]
    account_data.delete_model_workspace(item["workspace_id"])
    assert account_data.load_model_workspaces("budget_impact") == []
