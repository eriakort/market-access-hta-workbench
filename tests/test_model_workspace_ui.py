import pandas as pd
import streamlit as st

from ma.pages.model_workspace_ui import (
    apply_pending_workspace, collect_workspace_inputs,
)


def test_workspace_pending_restores_scalar_and_editor_inputs():
    st.session_state.clear()
    st.session_state["markov_pending_workspace"] = {
        "inputs": {
            "mk_cycles": 30,
            "mk_states": [{"State": "Well", "Cost per cycle": 10, "Utility per year": 0.9}],
            "mk_matrix_drug": [[0.8, 0.2], [0.0, 1.0]],
        }
    }

    apply_pending_workspace("markov", dataframe_keys={"mk_states"})

    assert st.session_state["mk_cycles"] == 30
    assert isinstance(st.session_state["mk_states"], pd.DataFrame)
    assert st.session_state["mk_states"].iloc[0]["State"] == "Well"
    assert st.session_state["mk_matrix_drug"] == [[0.8, 0.2], [0.0, 1.0]]
    assert "markov_pending_workspace" not in st.session_state


def test_collect_workspace_inputs_serialises_dataframes_and_scalars():
    st.session_state.clear()
    st.session_state["psa_price"] = 7200
    st.session_state["mk_states"] = pd.DataFrame(
        [{"State": "Well", "Utility": 0.9}]
    )

    snapshot = collect_workspace_inputs(["psa_price", "mk_states", "missing"])

    assert snapshot == {
        "psa_price": 7200,
        "mk_states": [{"State": "Well", "Utility": 0.9}],
    }
