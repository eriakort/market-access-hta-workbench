"""Reusable Streamlit controls for saved modelling scenarios."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from ma.account_data import delete_model_workspace, load_model_workspaces, save_model_workspace
from ma.model_workspaces import (
    export_workspace, import_workspace, new_workspace, validate_workspace,
)


def _json_value(value):
    if isinstance(value, pd.DataFrame):
        return value.to_dict(orient="records")
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, dict):
        return {str(k): _json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(v) for v in value]
    return value


def apply_pending_workspace(prefix: str, dataframe_keys=()) -> None:
    """Apply a selected workspace before Streamlit creates its keyed widgets."""
    pending = st.session_state.pop(f"{prefix}_pending_workspace", None)
    if not pending:
        return
    frame_keys = set(dataframe_keys)
    for key, value in pending.get("inputs", {}).items():
        if key in frame_keys and isinstance(value, list):
            value = pd.DataFrame(value)
        st.session_state[key] = value


def collect_workspace_inputs(widget_keys) -> dict:
    """Take a JSON-safe snapshot of the current keyed model controls."""
    return {
        key: _json_value(st.session_state[key])
        for key in widget_keys
        if key in st.session_state
    }


def render_workspace_manager(model_type: str, current_inputs: dict, prefix: str,
                             title: str = "Saved model workspaces") -> None:
    """Render save/open/rename/duplicate/delete and portable JSON controls."""
    st.markdown(f"### {title}")
    st.caption(
        "Save editable inputs with assumptions and source provenance. Reopening restores "
        "the inputs and recalculates the model; saved outputs are not treated as authoritative."
    )
    if st.session_state.get("ma_guest_mode"):
        st.info("Guest workspaces are temporary to this browser session. Export JSON to keep a copy.")

    with st.expander("Save current scenario", expanded=False):
        name = st.text_input("Workspace name", value=f"Untitled {model_type.replace('_', ' ').upper()} scenario",
                             key=f"{prefix}_ws_new_name")
        assumptions = st.text_area("Structural and parameter assumptions", key=f"{prefix}_ws_assumptions")
        sources = st.text_area("Source notes / provenance", key=f"{prefix}_ws_sources")
        if st.button("Save current model", key=f"{prefix}_ws_save"):
            try:
                item = new_workspace(model_type, name, current_inputs, assumptions, sources)
                save_model_workspace(item)
                st.success(f"Saved “{item['name']}”.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save workspace: {exc}")

    try:
        items = load_model_workspaces(model_type)
    except Exception as exc:
        st.error(f"Could not load saved workspaces: {exc}")
        items = []
    if items:
        by_id = {item["workspace_id"]: item for item in items}
        selected_id = st.selectbox(
            "Saved scenarios", list(by_id),
            format_func=lambda key: f"{by_id[key]['name']} · updated {by_id[key]['updated_at'][:10]}",
            key=f"{prefix}_ws_selected",
        )
        selected = by_id[selected_id]
        a, b, c = st.columns(3)
        if a.button("Open / recalculate", key=f"{prefix}_ws_open", use_container_width=True):
            st.session_state[f"{prefix}_pending_workspace"] = selected
            st.rerun()
        if b.button("Duplicate", key=f"{prefix}_ws_duplicate", use_container_width=True):
            try:
                copy_name = (selected["name"][:94] + " copy")
                copy = new_workspace(model_type, copy_name, selected["inputs"],
                                     selected["assumptions"], selected["source_notes"])
                save_model_workspace(copy)
                st.success("Workspace duplicated.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not duplicate workspace: {exc}")
        if c.button("Delete", key=f"{prefix}_ws_delete", use_container_width=True):
            try:
                delete_model_workspace(selected_id)
                st.session_state.pop(f"{prefix}_ws_selected", None)
                st.success("Workspace deleted.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not delete workspace: {exc}")

        rename_col, export_col = st.columns(2)
        new_name = rename_col.text_input("Rename selected workspace", value=selected["name"],
                                         key=f"{prefix}_ws_rename")
        if rename_col.button("Save name", key=f"{prefix}_ws_rename_btn"):
            try:
                renamed = validate_workspace({
                    **selected, "name": new_name,
                    "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }, model_type)
                save_model_workspace(renamed)
                st.success("Workspace renamed.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not rename workspace: {exc}")
        export_col.download_button(
            "Export selected workspace (JSON)", export_workspace(selected),
            file_name=f"{selected['workspace_id']}.json", mime="application/json",
            key=f"{prefix}_ws_export", use_container_width=True,
        )
    else:
        st.caption(f"No saved {model_type.replace('_', ' ')} workspaces yet.")

    upload = st.file_uploader("Import workspace JSON", type=["json"], key=f"{prefix}_ws_import")
    if st.button("Import workspace", disabled=upload is None, key=f"{prefix}_ws_import_btn"):
        try:
            if upload is None:
                return
            imported = import_workspace(upload.getvalue(), model_type)
            save_model_workspace(imported)
            st.success("Workspace imported.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not import workspace: {exc}")
