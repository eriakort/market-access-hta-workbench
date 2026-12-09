"""Indirect treatment comparison (Bucher) page."""
import streamlit as st

from ma import itc
from ma.ui import page_header, section_title, tile_html


def render():
    page_header("Europe · Indirect comparison", "Anchored indirect comparison (Bucher)",
                "When a JCA PICO asks for a comparator your trial did not include, an anchored indirect comparison "
                "through a common comparator is the first tool assessors expect.", chip="Used with JCA PICO gaps")
    measure = st.radio("Effect measure", ["Hazard ratio", "Odds ratio", "Risk ratio"], horizontal=True, key="itc_m")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        with st.container(border=True):
            section_title("A", "Your drug vs common comparator C", "e.g. Drug X vs docetaxel")
            r_ac = st.number_input(f"{measure} A vs C", value=0.70, min_value=0.01, step=0.01, key="itc_ac")
            l_ac = st.number_input("95% CI lower", value=0.55, min_value=0.001, step=0.01, key="itc_acl")
            u_ac = st.number_input("95% CI upper", value=0.89, min_value=0.002, step=0.01, key="itc_acu")
    with c2:
        with st.container(border=True):
            section_title("B", "Requested comparator vs C", "e.g. docetaxel + nintedanib vs docetaxel")
            r_bc = st.number_input(f"{measure} B vs C", value=0.85, min_value=0.01, step=0.01, key="itc_bc")
            l_bc = st.number_input("95% CI lower ", value=0.70, min_value=0.001, step=0.01, key="itc_bcl")
            u_bc = st.number_input("95% CI upper ", value=1.03, min_value=0.002, step=0.01, key="itc_bcu")
    try:
        r, lo, hi, p = itc.bucher(r_ac, (l_ac, u_ac), r_bc, (l_bc, u_bc))
    except ValueError:
        st.error("Each confidence interval needs 0 < lower < upper.")
        return
    a, b, c = st.columns(3)
    a.markdown(tile_html(f"{measure} A vs B", f"{r:.2f}", "indirect estimate"), unsafe_allow_html=True)
    b.markdown(tile_html("95% CI", f"{lo:.2f} – {hi:.2f}", "wider than either trial",
                         tone="caution" if lo < 1 < hi else "positive"), unsafe_allow_html=True)
    c.markdown(tile_html("p-value", f"{p:.3f}", "two-sided"), unsafe_allow_html=True)
    if lo < 1 < hi:
        st.warning("The interval crosses 1: the indirect comparison cannot show a difference between A and B.")
    st.caption("Bucher method: ln(A vs B) = ln(A vs C) − ln(B vs C); the variances add. It keeps randomisation "
               "within each trial but assumes the trials are similar in effect modifiers (transitivity). "
               "Unanchored comparisons (no common comparator) need much stronger assumptions.")
