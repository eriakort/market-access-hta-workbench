"""The optional AI critique panel, shared by every page that scores written prose.

Rendering only — the logic, guardrails and disclosure live in ``ma.ai``. The panel
is deliberately quiet: it is collapsed, it says plainly when no provider is
configured, and it never replaces the deterministic feedback above it.
"""
from __future__ import annotations

import streamlit as st

from ma import ai
from ma.ui import pill_html

STATE = "ai_critiques"
LEDGER = "ai_ledger"

_TONE = {"ok": "positive", "refused": "caution", "disabled": "neutral", "error": "negative"}
_HEADLINE = {
    "ok": "Critique returned",
    "refused": "Refused — no critique invented",
    "disabled": "Offline: AI critique is not configured",
    "error": "Provider call failed",
}


def stored(key: str) -> dict | None:
    """The stored critique for one answer, for export footers."""
    return st.session_state.get(STATE, {}).get(key)


def _remember(key: str, result: ai.Critique, task: str) -> None:
    st.session_state.setdefault(STATE, {})[key] = ai.ledger_entry(result, task)


def _governance(request: ai.Request, cfg: ai.Settings) -> None:
    with st.expander("What is sent, and what is not"):
        st.markdown(
            "- **Sent:** your answer, the rubric, the task, and the evidence rows below. Nothing else.\n"
            "- **Never sent:** your progress file, your other answers, any identity or account data.\n"
            "- **The score is not sent as a verdict to change.** It is context; the rules in the "
            "module still decide it.\n"
            "- **Guardrails are enforced here, not requested politely:** citations are checked "
            "against the supplied row ids and every number in the reply is checked against the "
            "answer, rubric and evidence. Anything unsupported is reported under the critique.\n"
            f"- **Provider:** {cfg.provider.label} · `{cfg.model}` · prompt `{ai.PROMPT_VERSION}` "
            f"· sha256 `{ai.prompt_sha(request)}`"
        )
        st.code(ai.prompt_text(request), language="text")


def panel(*, key: str, task: str, answer: str, rubric: tuple[ai.RubricPoint, ...],
          evidence: ai.EvidencePack, audience: str = "an HTA or payer reviewer",
          word_limit: int = 120, expanded: bool = False) -> None:
    """Render the optional critique for one written answer."""
    cfg = ai.settings()
    request = ai.Request(task=task, answer=answer, rubric=rubric, evidence=evidence,
                         audience=audience, word_limit=word_limit)

    with st.expander("AI critique — optional, advisory, disclosed", expanded=expanded):
        if not cfg.enabled:
            st.markdown(
                f"{pill_html('OFFLINE', 'neutral')} The deterministic feedback above is the default "
                "and always works without a network. To switch the second reader on, add a provider "
                "key in **Settings → Environment variables** — `OPENAI_API_KEY` or "
                "`ANTHROPIC_API_KEY` (optionally `AI_PROVIDER`, `AI_MODEL`, `AI_BASE_URL`).",
                unsafe_allow_html=True,
            )
            st.caption(f"Currently unavailable: {cfg.reason}.")
            _governance(request, cfg)
            return

        st.caption(f"{cfg.provider.label} · `{cfg.model}` · prompt `{ai.PROMPT_VERSION}` · "
                   "your rubric score is not changed by this layer.")
        _governance(request, cfg)

        blocked = ai.insufficient(request)
        if st.button("Get AI critique", key=f"ai_run_{key}", type="primary", disabled=bool(blocked)):
            with st.spinner("Asking the provider…"):
                result = ai.critique(request, cfg)
            _remember(key, result, task)
        if blocked:
            st.caption(f"Not available yet: {blocked}")

        result = st.session_state.get(STATE, {}).get(key)
        if not result:
            return

        status = result.get("status", "error")
        st.markdown(pill_html(_HEADLINE.get(status, status.upper()), _TONE.get(status, "neutral")),
                    unsafe_allow_html=True)
        if status in ("refused", "error", "disabled"):
            st.caption(result.get("reason") or "No reason given.")
        if status != "ok":
            return

        for strength in result.get("strengths", []):
            st.markdown(f"**+** {strength}")
        for gap in result.get("gaps", []):
            code = f"`{gap['rubric_code']}` " if gap.get("rubric_code") else ""
            st.markdown(f"**−** {code}{gap['comment']}")
        if result.get("next_step"):
            st.markdown(f"**Next step.** {result['next_step']}")
        if result.get("citations"):
            st.caption("Cites: " + ", ".join(f"[{c}]" for c in result["citations"]))
        for warning in result.get("guardrail_warnings", []):
            st.warning(warning)

        st.markdown(result.get("disclosure", ""))
        st.download_button(
            "Download the critique with its disclosure",
            _export(result, task),
            file_name=f"ai-critique-{key}.md",
            mime="text/markdown",
            key=f"ai_md_{key}",
        )


def _export(result: dict, task: str) -> str:
    lines = [f"# AI critique — {result.get('provider', '')} / {result.get('model', '')}", "",
             f"**Task.** {task}", ""]
    if result.get("strengths"):
        lines += ["## Strengths"] + [f"- {s}" for s in result["strengths"]] + [""]
    if result.get("gaps"):
        lines += ["## Gaps"] + [f"- {g.get('rubric_code', '')} {g['comment']}".strip()
                                for g in result["gaps"]] + [""]
    if result.get("next_step"):
        lines += ["## Next step", result["next_step"], ""]
    for warning in result.get("guardrail_warnings", []):
        lines.append(f"> Guardrail: {warning}")
    return "\n".join(lines).strip() + "\n" + ai.artefact_footer(result)
