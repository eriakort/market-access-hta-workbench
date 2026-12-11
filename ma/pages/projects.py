"""Guided, evidence-aware practical project workspaces."""
from __future__ import annotations

import json
import streamlit as st

from ma.project_workspaces import (
    DELIVERABLES, MIN_DELIVERABLE_CHARS, RUBRIC, completion_report,
    empty_workspace, export_workspace, project_id, rubric_average,
    validate_workspace,
)
from ma.ui import page_header
from ma.account_data import save_project_workspace


def _workspace(name: str) -> dict:
    workspaces = st.session_state.setdefault("heor_project_workspaces", {})
    key = project_id(name)
    if key not in workspaces:
        workspaces[key] = empty_workspace(name)
    return workspaces[key]


def render(projects: dict) -> None:
    page_header(
        "Learn · Big Projects",
        "Guided HEOR project studios",
        "Produce auditable work products, document evidence and assumptions, and export your portfolio workspace.",
    )
    if st.session_state.get("ma_guest_mode"):
        st.info("Guest mode: project workspaces are temporary. Use the JSON export below to keep a copy; sign in to enable automatic account saving.")
    names = list(projects)
    workspaces = st.session_state.setdefault("heor_project_workspaces", {})
    reports = {name: completion_report(_workspace(name)) for name in names}
    complete_count = sum(report["complete"] for report in reports.values())
    st.progress(complete_count / max(len(names), 1))
    st.caption(f"{complete_count} of {len(names)} projects have all required work products.")
    selected = st.selectbox("Project studio", names, key="guided_project_selected")
    definition = projects[selected]
    workspace = _workspace(selected)
    report = completion_report(workspace)

    left, right = st.columns([3, 1])
    with left:
        st.subheader(selected)
        st.write(f"**Category:** {definition['category']} · **Duration:** {definition['duration']}")
        st.write(f"**Real-world grounding:** {definition['real_world']}")
        st.write(f"**Goal:** {definition['goal']}")
    with right:
        st.metric("Work products", f"{report['completed_count']}/{report['total_count']}")
        if report["complete"]:
            st.success("All work products drafted")
        else:
            st.info(f"{len(report['missing'])} work products need attention")

    with st.expander("Project questions and suggested activities"):
        st.markdown("**Questions to investigate**")
        for question in definition.get("understanding_focus", []):
            st.write(f"- {question}")
        st.markdown("**Suggested activities**")
        for i, step in enumerate(definition.get("steps", []), 1):
            st.write(f"{i}. {step}")

    st.markdown("### Required work products")
    st.caption(f"Each section needs a substantive draft (at least {MIN_DELIVERABLE_CHARS} characters) to count as drafted. This is a completeness gate, not a quality or competency judgement.")
    tabs = st.tabs(["1–4 · Scope & design", "5–8 · Evidence & analysis", "9–12 · QA & defence"])
    for tab, start, end in zip(tabs, (0, 4, 8), (4, 8, 12)):
        with tab:
            for key, title, prompt in DELIVERABLES[start:end]:
                st.markdown(f"**{title}**")
                st.caption(prompt)
                workspace["deliverables"][key] = st.text_area(
                    title, value=workspace["deliverables"].get(key, ""),
                    height=130, key=f"guided_{project_id(selected)}_{key}",
                    label_visibility="collapsed",
                )
                drafted = len(workspace["deliverables"][key].strip()) >= MIN_DELIVERABLE_CHARS
                st.caption("Draft captured" if drafted else f"Not yet drafted · {MIN_DELIVERABLE_CHARS} characters minimum")

    st.markdown("### Independent review and reflection")
    c1, c2 = st.columns(2)
    with c1:
        for key, description in RUBRIC.items():
            workspace["rubric"][key] = st.select_slider(
                description, options=[1, 2, 3, 4],
                value=workspace["rubric"].get(key, 2),
                format_func=lambda value: {1: "1 · Needs major work", 2: "2 · Developing", 3: "3 · Competent draft", 4: "4 · Strong and defensible"}[value],
                key=f"guided_{project_id(selected)}_rubric_{key}",
            )
    with c2:
        workspace["reviewer_feedback"] = st.text_area(
            "Reviewer / peer feedback", value=workspace.get("reviewer_feedback", ""),
            height=170, key=f"guided_{project_id(selected)}_feedback",
        )
        workspace["reflection"] = st.text_area(
            "What would change your conclusion?", value=workspace.get("reflection", ""),
            height=110, key=f"guided_{project_id(selected)}_reflection",
        )
    average = rubric_average(workspace)
    if average is not None:
        st.metric("Self-review rubric average", f"{average:.2f}/4")
        st.caption("Self-ratings are reflective prompts only; they are not externally verified competency scores.")
    workspaces[project_id(selected)] = workspace
    saved_snapshots = st.session_state.setdefault("heor_project_workspaces_saved", {})
    snapshot_data = {key: value for key, value in workspace.items() if key != "updated_at"}
    snapshot = json.dumps(snapshot_data, sort_keys=True, ensure_ascii=False)
    if saved_snapshots.get(project_id(selected)) != snapshot:
        try:
            workspace["updated_at"] = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds")
            save_project_workspace(workspace)
            saved_snapshots[project_id(selected)] = snapshot
        except Exception as exc:
            st.error(f"Could not save this workspace to your account: {exc}")

    if report["complete"]:
        st.success("All 12 required work products have a draft. The project is complete as a drafting workflow, not independently validated.")
    else:
        with st.expander("Outstanding work products"):
            for item in report["missing"]:
                st.write(f"- {item}")

    st.markdown("---")
    st.subheader("Portable project portfolio")
    export_col, import_col = st.columns(2)
    with export_col:
        st.download_button(
            "Export project workspace (JSON)",
            data=export_workspace(workspace),
            file_name=f"{project_id(selected)}-workspace.json",
            mime="application/json",
            key=f"guided_export_{project_id(selected)}",
            use_container_width=True,
        )
        brief_path = definition.get("brief")
        if brief_path:
            try:
                with open(brief_path, "rb") as brief:
                    st.download_button(
                        "Download original project brief", brief.read(),
                        file_name=brief_path.rsplit("/", 1)[-1],
                        key=f"guided_brief_{project_id(selected)}",
                        use_container_width=True,
                    )
            except OSError:
                st.caption("Original brief is not available in this deployment.")
    with import_col:
        upload = st.file_uploader(
            "Import a previously exported workspace",
            type=["json"], key=f"guided_import_{project_id(selected)}",
        )
        if st.button("Restore workspace", disabled=upload is None, key=f"guided_restore_{project_id(selected)}"):
            try:
                if upload is None or upload.size > 1_000_000:
                    raise ValueError("Choose a JSON workspace smaller than 1 MB.")
                restored = validate_workspace(json.loads(upload.getvalue()), expected_project=selected)
                workspaces[project_id(selected)] = restored
                st.session_state["heor_project_workspaces"] = workspaces
                try:
                    save_project_workspace(restored)
                    restored_snapshot = {key: value for key, value in restored.items() if key != "updated_at"}
                    st.session_state.setdefault("heor_project_workspaces_saved", {})[project_id(selected)] = json.dumps(
                        restored_snapshot, sort_keys=True, ensure_ascii=False
                    )
                except Exception as exc:
                    st.error(f"Workspace restored in this session but could not be saved to your account: {exc}")
                st.success("Workspace restored. Review the imported work products before continuing.")
                st.rerun()
            except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
                st.error(f"Could not restore workspace: {exc}")

    st.caption("Your workspace is automatically saved to your signed-in account. JSON export remains available as a portable backup.")
