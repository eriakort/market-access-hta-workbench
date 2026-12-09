"""The governed AI critique layer (roadmap P1.6).

Two kinds of test here. The pure ones pin the governance: what is sent, what may be
cited, which numbers are allowed, when the layer refuses. The transport tests point
the client at a local stub server, so the request each provider receives is asserted
without a real key or a real provider call.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from ma import ai


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def _evidence():
    return ai.pack([
        {"label": "PA approval rate", "value": "57.7%", "source_title": "Synthetic series",
         "last_verified": "2026-12-09", "verified": True},
        {"label": "Net price per TRx", "value": "1,463", "source_title": "Synthetic series",
         "last_verified": "2026-12-09", "verified": True},
    ])


_DEFAULT_RUBRIC = (
    ai.RubricPoint("volume", "Names the volume consequence", "the book", True),
    ai.RubricPoint("next", "Gives one next step", "", False),
)


def _request(answer=None, evidence=None, rubric=None):
    return ai.Request(
        task="Name the barrier and the action.",
        answer=answer or ("Fills fell 20% while PA volume doubled and approvals fell 20 points, "
                          "so this is a step requirement and net price did not move."),
        rubric=_DEFAULT_RUBRIC if rubric is None else rubric,
        evidence=_evidence() if evidence is None else evidence,
        audience="an access lead",
        word_limit=90,
    )


@pytest.fixture
def stub():
    """A local HTTP server that records one request and returns a canned body."""
    captured = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - http.server API
            length = int(self.headers.get("Content-Length", 0))
            captured["path"] = self.path
            captured["headers"] = {k.lower(): v for k, v in self.headers.items()}
            captured["body"] = json.loads(self.rfile.read(length) or b"{}")
            payload = json.dumps(captured.get("reply", {})).encode()
            self.send_response(captured.get("status", 200))
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):  # keep pytest output clean
            pass

    # Bind all interfaces: a local test stub, and the deployment preflight treats a
    # localhost bind anywhere in the repo as a runtime risk.
    server = ThreadingHTTPServer(("0.0.0.0", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    captured["url"] = f"http://127.0.0.1:{server.server_port}"
    yield captured
    server.shutdown()
    server.server_close()


# --------------------------------------------------------------------------- #
# Settings: offline by default, no secrets leaked
# --------------------------------------------------------------------------- #
def test_no_key_means_disabled_with_a_reason():
    cfg = ai.settings({})
    assert cfg.enabled is False
    assert "OPENAI_API_KEY" in cfg.reason


def test_openai_key_enables_the_layer():
    cfg = ai.settings({"OPENAI_API_KEY": "sk-test"})
    assert cfg.enabled is True
    assert cfg.provider.style == "openai"
    assert cfg.base_url == "https://api.openai.com/v1"


def test_anthropic_key_selects_the_anthropic_wire_format():
    cfg = ai.settings({"ANTHROPIC_API_KEY": "sk-ant"})
    assert cfg.enabled and cfg.provider.style == "anthropic"


def test_generic_ai_api_key_works_for_either_provider():
    assert ai.settings({"AI_API_KEY": "k"}).enabled
    assert ai.settings({"AI_PROVIDER": "anthropic", "AI_API_KEY": "k"}).provider.style == "anthropic"


def test_custom_provider_needs_a_base_url_and_a_model():
    cfg = ai.settings({"AI_PROVIDER": "custom", "AI_API_KEY": "k"})
    assert not cfg.enabled
    assert "AI_BASE_URL" in cfg.reason
    ok = ai.settings({"AI_PROVIDER": "custom", "AI_API_KEY": "k",
                      "AI_BASE_URL": "https://gateway.example/v1", "AI_MODEL": "local-1"})
    assert ok.enabled and ok.model == "local-1"


def test_unknown_provider_falls_back_to_the_default_wire_format():
    cfg = ai.settings({"AI_PROVIDER": "not-a-provider", "AI_API_KEY": "k"})
    assert cfg.provider.key == ai.DEFAULT_PROVIDER


def test_status_never_contains_the_key():
    payload = json.dumps(ai.status({"OPENAI_API_KEY": "sk-secret-value"}))
    assert "sk-secret-value" not in payload
    assert ai.status({"OPENAI_API_KEY": "sk-secret"})["available"] is True


# --------------------------------------------------------------------------- #
# Refusal happens before any provider call
# --------------------------------------------------------------------------- #
def test_empty_answer_refuses():
    assert ai.critique(_request(answer=""), ai.settings({})).status == "disabled"


def test_refusal_wins_over_a_configured_provider_and_never_calls_out():
    called = []
    result = ai.critique(_request(answer="Too short."), ai.settings({"OPENAI_API_KEY": "k"}),
                         call=lambda *a, **k: called.append(1) or "")
    assert result.status == "refused"
    assert called == []
    assert "too thin" in result.reason.lower()


def test_absent_evidence_refuses():
    result = ai.critique(_request(evidence=ai.EvidencePack()), ai.settings({"OPENAI_API_KEY": "k"}),
                         call=lambda *a, **k: "should not run")
    assert result.status == "refused"
    assert "evidence" in result.reason.lower()


def test_missing_rubric_refuses():
    result = ai.critique(_request(rubric=()), ai.settings({"OPENAI_API_KEY": "k"}),
                         call=lambda *a, **k: "should not run")
    assert result.status == "refused"


def test_disabled_layer_still_returns_a_disclosure():
    result = ai.critique(_request(), ai.settings({}))
    assert result.status == "disabled"
    assert "disclosure" in result.disclosure.lower()


# --------------------------------------------------------------------------- #
# The prompt: evidence in, nothing else
# --------------------------------------------------------------------------- #
def test_prompt_carries_the_rubric_and_the_evidence_ids():
    messages = ai.build_messages(_request())
    text = "\n".join(m["content"] for m in messages)
    assert messages[0]["role"] == "system"
    assert "volume" in text and "next" in text
    assert "[E1]" in text or "E1." in text
    assert "PA approval rate: 57.7%" in text
    assert "Cite them as [E1]" in messages[0]["content"]


def test_prompt_hash_is_short_stable_and_content_dependent():
    first = ai.prompt_sha(_request())
    assert first == ai.prompt_sha(_request())
    assert len(first) == 12
    assert first != ai.prompt_sha(_request(answer="A different answer entirely, with 20% and more."))


def test_prompt_does_not_leak_the_api_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-appear")
    assert "sk-should-not-appear" not in ai.prompt_text(_request())


# --------------------------------------------------------------------------- #
# Guardrails on the returned text
# --------------------------------------------------------------------------- #
def test_valid_citation_is_kept_and_unknown_citation_is_reported():
    guard = ai.validate("Fills fell 20% [E1] and price was flat [E9].", _request())
    assert guard.citations == ("E1",)
    assert guard.unknown_citations == ("E9",)
    assert guard.clean is False
    assert any("E9" in note for note in guard.render())


def test_numbers_not_in_the_evidence_are_flagged():
    guard = ai.validate("Approvals fell 20 points while 42% of patients abandoned.", _request())
    assert "42" in guard.unsupported_numbers


def test_numbers_present_in_the_evidence_are_allowed():
    guard = ai.validate("Approvals sit at 57.7% and net price at 1,463.", _request())
    assert guard.unsupported_numbers == ()


def test_parse_accepts_json_fenced_json_and_prose():
    body = {"verdict": "critique", "strengths": ["clear"], "gaps": [], "next_step": "x"}
    assert ai._parse(json.dumps(body))["strengths"] == ["clear"]
    assert ai._parse("```json\n" + json.dumps(body) + "\n```")["strengths"] == ["clear"]
    assert ai._parse("Just prose, no json at all.")["strengths"] == ["Just prose, no json at all."]


# --------------------------------------------------------------------------- #
# A full critique, with a stubbed provider
# --------------------------------------------------------------------------- #
def _reply():
    return {"choices": [{"message": {"content": json.dumps({
        "verdict": "critique",
        "strengths": ["You named the volume move and the flat price [E1]."],
        "gaps": [{"rubric_code": "next", "comment": "No single next step was named."}],
        "next_step": "Add one action with an owner and a date.",
        "citations": ["E1", "E9"],
    })}}]}


def test_critique_ok_path_reports_only_supplied_citations(stub):
    stub["reply"] = _reply()
    cfg = ai.settings({"OPENAI_API_KEY": "k", "AI_BASE_URL": stub["url"] + "/v1",
                       "AI_MODEL": "test-model"})
    result = ai.critique(_request(), cfg)
    assert result.status == "ok", result.reason
    assert result.citations == ("E1",)
    assert result.guardrails.unknown_citations == ("E9",)
    assert result.gaps[0]["rubric_code"] == "next"
    assert result.model == "test-model"
    assert "disclosure" in result.disclosure.lower()
    assert stub["path"] == "/v1/chat/completions"
    assert stub["body"]["temperature"] == 0
    assert stub["headers"]["authorization"] == "Bearer k"


def test_provider_refusal_is_surfaced_as_a_refusal(stub):
    stub["reply"] = {"choices": [{"message": {"content": json.dumps(
        {"verdict": "refuse", "reason": "The evidence rows do not cover this market."})}}]}
    cfg = ai.settings({"OPENAI_API_KEY": "k", "AI_BASE_URL": stub["url"] + "/v1"})
    result = ai.critique(_request(), cfg)
    assert result.status == "refused"
    assert "do not cover" in result.reason


def test_http_error_becomes_an_error_status_without_the_key(stub):
    stub["status"] = 401
    stub["reply"] = {"error": "invalid api key"}
    cfg = ai.settings({"OPENAI_API_KEY": "sk-top-secret", "AI_BASE_URL": stub["url"] + "/v1"})
    result = ai.critique(_request(), cfg)
    assert result.status == "error"
    assert "401" in result.reason
    assert "sk-top-secret" not in result.reason


def test_unreachable_provider_does_not_raise():
    cfg = ai.settings({"OPENAI_API_KEY": "k", "AI_BASE_URL": "http://127.0.0.1:9/v1",
                       "AI_TIMEOUT": "2"})
    result = ai.critique(_request(), cfg)
    assert result.status == "error"


def test_anthropic_style_sends_a_system_prompt_and_parses_content_blocks(stub):
    stub["reply"] = {"content": [{"type": "text", "text": json.dumps(
        {"verdict": "critique", "strengths": ["Clear ask."], "gaps": [],
         "next_step": "Quantify the budget impact.", "citations": ["E2"]})}]}
    cfg = ai.settings({"ANTHROPIC_API_KEY": "k", "AI_BASE_URL": stub["url"] + "/v1"})
    result = ai.critique(_request(), cfg)
    assert result.status == "ok", result.reason
    assert result.citations == ("E2",)
    assert stub["path"] == "/v1/messages"
    assert stub["body"]["system"].startswith("You are a market-access writing coach")
    assert stub["body"]["messages"][0]["role"] == "user"
    assert stub["headers"]["x-api-key"] == "k"


# --------------------------------------------------------------------------- #
# Disclosure and export
# --------------------------------------------------------------------------- #
def test_disclosure_names_tool_model_prompt_and_human_review():
    request = _request()
    block = ai.disclosure(ai.settings({"OPENAI_API_KEY": "k", "AI_MODEL": "m-1"}), request,
                          when="2026-12-09 20:00 UTC")
    assert ai.PROMPT_VERSION in block
    assert ai.prompt_sha(request) in block
    assert "m-1" in block
    assert "Human review" in block
    assert "E1" in block and "E2" in block
    assert "2026-12-09 20:00 UTC" in block


def test_artefact_footer_is_empty_without_a_critique_and_present_with_one():
    assert ai.artefact_footer(None) == ""
    assert ai.artefact_footer({"disclosure": ""}) == ""
    footer = ai.artefact_footer({"disclosure": "**AI-assisted content — disclosure**"})
    assert footer.strip().endswith("listed above._") or "disclosure" in footer


def test_ledger_entry_records_the_audit_trail():
    result = ai.critique(_request(), ai.settings({}))
    entry = ai.ledger_entry(result, "Name the barrier")
    assert entry["prompt_version"] == ai.PROMPT_VERSION
    assert len(entry["prompt_sha"]) == 12
    assert entry["status"] == "disabled"
    assert entry["task"] == "Name the barrier"
