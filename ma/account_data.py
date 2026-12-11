"""RLS-protected persistence for each Market Access Workbench account."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import quote

import streamlit as st

from ma.auth import AuthError, rest_request
from ma.progress import empty_progress
from ma.project_workspaces import validate_workspace


def _user_id() -> str:
    user_id = st.session_state.get("ma_data_owner")
    if not user_id:
        raise AuthError("Sign in is required to save account data.")
    return user_id


def load_user_progress() -> dict:
    if st.session_state.get("ma_guest_mode"):
        progress = empty_progress()
        progress.update({"training": set(), "entry": set(), "academy_completed": set()})
        return progress
    user_id = _user_id()
    rows = rest_request(
        "GET",
        f"/rest/v1/ma_user_progress?select=payload&user_id=eq.{quote(user_id)}",
    )
    progress = empty_progress()
    progress["training"] = set()
    progress["entry"] = set()
    progress["academy_completed"] = set()
    if not rows:
        return progress
    payload = rows[0].get("payload") or {}
    for key in ("cases", "questions", "quiz", "mission_notes", "competencies"):
        if isinstance(payload.get(key), dict):
            progress[key] = payload[key]
    for key in ("training", "entry", "academy_completed"):
        if isinstance(payload.get(key), list):
            progress[key] = set(str(value) for value in payload[key])
    if isinstance(payload.get("tests"), list):
        progress["tests"] = [item for item in payload["tests"] if isinstance(item, dict)]
    return progress


def serialise_progress(progress: dict) -> dict:
    """Convert session values into JSON-safe account payloads."""
    payload = {}
    for key, value in progress.items():
        if isinstance(value, set):
            payload[key] = sorted(value)
        elif isinstance(value, (dict, list, str, int, float, bool)) or value is None:
            payload[key] = value
    return payload


def save_user_progress(progress: dict) -> None:
    if st.session_state.get("ma_guest_mode"):
        return  # Guest data stays in session state; never write it to Supabase.
    user_id = _user_id()
    payload = serialise_progress(progress)
    rest_request(
        "POST",
        "/rest/v1/ma_user_progress?on_conflict=user_id",
        {"user_id": user_id, "payload": payload, "schema_version": 1,
         "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
        prefer="resolution=merge-duplicates,return=minimal",
    )


def load_project_workspaces() -> dict:
    if st.session_state.get("ma_guest_mode"):
        return {}
    user_id = _user_id()
    rows = rest_request(
        "GET",
        f"/rest/v1/ma_project_workspaces?select=project_id,payload&user_id=eq.{quote(user_id)}",
    )
    workspaces = {}
    for row in rows or []:
        try:
            workspace = validate_workspace(row.get("payload"))
            if workspace["project_id"] == row.get("project_id"):
                workspaces[workspace["project_id"]] = workspace
        except (ValueError, TypeError):
            continue
    return workspaces


def save_project_workspace(workspace: dict) -> None:
    if st.session_state.get("ma_guest_mode"):
        return  # Guest workspaces stay in session state; never write to Supabase.
    user_id = _user_id()
    clean = validate_workspace(workspace, expected_project=workspace.get("project_name"))
    rest_request(
        "POST",
        "/rest/v1/ma_project_workspaces?on_conflict=user_id,project_id",
        {"user_id": user_id, "project_id": clean["project_id"],
         "project_name": clean["project_name"], "payload": clean,
         "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
        prefer="resolution=merge-duplicates,return=minimal",
    )
