"""Optional AI critique layer, with governance (roadmap P1.6).

The workbench scores every written answer deterministically, offline, with rules
that live in the module next door. That stays the default: no key, no network, no
change in score. This module adds an *optional* second reader — a provider-agnostic
LLM that critiques the same answer against the same rubric.

The governance is the interesting part, and it is enforced in code rather than
requested in a prompt:

* **Evidence is supplied, not recalled.** The model receives an explicit evidence
  pack of sourced rows from the app's own data files. It may cite only those ids.
  Any other citation is dropped and reported as a guardrail violation.
* **Numbers are checked.** Every number in the critique must already appear in the
  answer, the rubric, the task or the evidence pack. Anything else is flagged as an
  unsupported figure — the audit trail for "no new facts".
* **Refusal beats invention.** An empty answer, an answer too thin to critique, or
  an empty evidence pack returns ``status="refused"`` *without* calling a provider.
* **The score never moves.** The deterministic rubric score is computed before the
  model is called and is passed in as context; the critique is advisory.
* **Every AI-assisted artefact carries a disclosure block** naming the tool, the
  provider, the model, the prompt version and hash, the date, and the human review
  requirement (ELEVATE-GenAI style).

Transport is stdlib ``urllib`` so the app keeps its pinned, audited dependency set.
Nothing here imports Streamlit; the rendering lives in ``ma.pages.aicritique``.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone

PROMPT_VERSION = "critique-v1"

# What the model is allowed to do, stated once so the prompt and the tests agree.
SYSTEM_PROMPT = (
    "You are a market-access writing coach inside a training tool for health economists.\n"
    "You critique one written answer against the rubric you are given.\n\n"
    "Hard rules, in order of importance:\n"
    "1. Use ONLY the evidence rows provided. They are numbered E1, E2, ... Cite them as [E1].\n"
    "2. Never introduce a fact, a market, a payer, a price, a date or a number that is not in "
    "the answer, the rubric or the evidence rows. If a claim would need evidence you do not "
    "have, say the evidence is missing instead of inventing it.\n"
    "3. If the evidence rows cannot support any useful critique, or the answer is too thin to "
    "assess, refuse: return {\"verdict\": \"refuse\", \"reason\": \"<why>\"} and nothing else.\n"
    "4. Do not change the rubric score. It is already computed and given to you; comment on "
    "the writing, not on the arithmetic.\n"
    "5. Be specific and short: at most 3 strengths, at most 3 gaps, one next step, under "
    "{limit} words in total. Quote the learner's own words when you can.\n\n"
    "Return ONE json object and no prose around it:\n"
    '{"verdict": "critique", "strengths": ["..."], "gaps": [{"rubric_code": "<code>", '
    '"comment": "..."}], "next_step": "...", "citations": ["E1"]}'
)

MAX_ANSWER_WORDS = 400
MIN_ANSWER_WORDS = 8


# --------------------------------------------------------------------------- #
# Providers
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Provider:
    """One wire format plus where to reach it."""

    key: str
    style: str          # "openai" | "anthropic"
    label: str
    base_url: str
    model: str
    key_env: tuple[str, ...]


PROVIDERS: dict[str, Provider] = {
    "openai": Provider(
        key="openai", style="openai", label="OpenAI",
        base_url="https://api.openai.com/v1", model="gpt-4o-mini",
        key_env=("OPENAI_API_KEY", "AI_API_KEY"),
    ),
    "anthropic": Provider(
        key="anthropic", style="anthropic", label="Anthropic",
        base_url="https://api.anthropic.com/v1", model="claude-sonnet-4-20250514",
        key_env=("ANTHROPIC_API_KEY", "AI_API_KEY"),
    ),
    "custom": Provider(
        key="custom", style="openai", label="OpenAI-compatible endpoint",
        base_url="", model="", key_env=("AI_API_KEY",),
    ),
}

DEFAULT_PROVIDER = "openai"


@dataclass(frozen=True)
class Settings:
    """Resolved provider configuration. ``enabled`` false means: stay offline."""

    provider: Provider
    model: str
    base_url: str
    api_key: str = ""
    timeout: float = 30.0
    max_tokens: int = 700
    enabled: bool = False
    reason: str = ""

    @property
    def label(self) -> str:
        return f"{self.provider.label} · {self.model}"


def _env(env: dict | None) -> dict:
    return dict(os.environ if env is None else env)


def settings(env: dict | None = None) -> Settings:
    """Read AI settings from the environment, never raising and never logging keys.

    Any provider name is accepted; ``AI_PROVIDER=custom`` requires ``AI_BASE_URL``
    and ``AI_MODEL`` so a self-hosted or gateway deployment can be used.
    """
    src = _env(env)
    raw = (src.get("AI_PROVIDER") or "").strip().lower()
    if raw:
        provider = PROVIDERS.get(raw, PROVIDERS[DEFAULT_PROVIDER])
    else:
        # No provider named: use the default, unless only another provider's key is set.
        provider = PROVIDERS[DEFAULT_PROVIDER]
        if not any((src.get(n) or "").strip() for n in provider.key_env):
            for candidate in PROVIDERS.values():
                if candidate.key == DEFAULT_PROVIDER:
                    continue
                if any((src.get(n) or "").strip() for n in candidate.key_env):
                    provider = candidate
                    break

    model = (src.get("AI_MODEL") or provider.model).strip()
    base_url = (src.get("AI_BASE_URL") or provider.base_url).strip().rstrip("/")
    key = ""
    for name in provider.key_env:
        if (src.get(name) or "").strip():
            key = src[name].strip()
            break

    try:
        timeout = float(src.get("AI_TIMEOUT") or 30)
    except (TypeError, ValueError):
        timeout = 30.0
    try:
        max_tokens = int(src.get("AI_MAX_TOKENS") or 700)
    except (TypeError, ValueError):
        max_tokens = 700

    reason = ""
    if not key:
        reason = f"no API key in Settings ({provider.key_env[0]})"
    elif not base_url:
        reason = "AI_BASE_URL is required when AI_PROVIDER=custom"
    elif not model:
        reason = "AI_MODEL is required when AI_PROVIDER=custom"

    return Settings(provider=provider, model=model, base_url=base_url, api_key=key,
                    timeout=timeout, max_tokens=max_tokens,
                    enabled=not reason, reason=reason)


def status(env: dict | None = None) -> dict:
    """UI-facing summary. Contains no secret material."""
    cfg = settings(env)
    return {
        "available": cfg.enabled,
        "reason": cfg.reason,
        "provider": cfg.provider.key,
        "provider_label": cfg.provider.label,
        "model": cfg.model,
        "prompt_version": PROMPT_VERSION,
    }


# --------------------------------------------------------------------------- #
# Evidence pack and rubric
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class EvidenceRow:
    """One sourced fact the model is allowed to use."""

    id: str
    label: str
    value: str
    source_title: str = ""
    source_url: str = ""
    last_verified: str = ""
    verified: bool = False

    def render(self) -> str:
        bits = [f"{self.id}. {self.label}: {self.value}"]
        if self.source_title:
            bits.append(f"(source: {self.source_title}")
            if self.last_verified:
                bits.append(f", checked {self.last_verified}")
            bits.append(")")
        return " ".join(bits)


@dataclass(frozen=True)
class EvidencePack:
    rows: tuple[EvidenceRow, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.rows)

    def __len__(self) -> int:
        return len(self.rows)

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(r.id for r in self.rows)

    def get(self, row_id: str) -> EvidenceRow | None:
        for row in self.rows:
            if row.id == row_id:
                return row
        return None

    def render(self) -> str:
        return "\n".join(row.render() for row in self.rows)

    def values(self) -> str:
        """All text the model may legitimately reuse, for the number check."""
        return "\n".join(f"{r.label} {r.value} {r.source_title}" for r in self.rows)


def pack(rows: list[dict], prefix: str = "E") -> EvidencePack:
    """Build a pack from dicts; ids are assigned in order so they stay stable."""
    out = []
    for i, row in enumerate(rows, start=1):
        out.append(EvidenceRow(
            id=f"{prefix}{i}",
            label=str(row.get("label", "")).strip(),
            value=str(row.get("value", "")).strip(),
            source_title=str(row.get("source_title", "")).strip(),
            source_url=str(row.get("source_url", "")).strip(),
            last_verified=str(row.get("last_verified", "")).strip(),
            verified=bool(row.get("verified", False)),
        ))
    return EvidencePack(tuple(out))


@dataclass(frozen=True)
class RubricPoint:
    """One thing the answer must do, with the deterministic verdict if known."""

    code: str
    label: str
    why: str = ""
    met: bool | None = None


@dataclass(frozen=True)
class Request:
    """Everything the critique is allowed to see. Nothing else is sent."""

    task: str
    answer: str
    rubric: tuple[RubricPoint, ...] = ()
    evidence: EvidencePack = EvidencePack()
    audience: str = "an HTA or payer reviewer"
    word_limit: int = 120

    @property
    def answer_words(self) -> int:
        return len(self.answer.split())


def insufficient(request: Request) -> str:
    """Return why a critique cannot honestly be produced, or '' when it can."""
    if not request.answer.strip():
        return "There is no answer to critique yet."
    if request.answer_words < MIN_ANSWER_WORDS:
        return f"The answer is under {MIN_ANSWER_WORDS} words — too thin to critique usefully."
    if request.answer_words > MAX_ANSWER_WORDS:
        return f"The answer is over {MAX_ANSWER_WORDS} words; cut it down first."
    if not request.evidence:
        return "No sourced evidence rows are attached, so the critique would be unsupported."
    if not request.rubric:
        return "No rubric is attached, so there is nothing to critique against."
    return ""


# --------------------------------------------------------------------------- #
# Prompt
# --------------------------------------------------------------------------- #
def build_messages(request: Request) -> list[dict]:
    """The exact messages sent to the provider. Deterministic and testable."""
    rubric = "\n".join(
        f"- [{p.code}] {p.label}" + (f" — {p.why}" if p.why else "")
        + ("" if p.met is None else f" (rubric verdict: {'met' if p.met else 'missing'})")
        for p in request.rubric
    )
    user = (
        f"TASK THE LEARNER WAS SET\n{request.task.strip()}\n\n"
        f"AUDIENCE\nThe critique is read by {request.audience}.\n\n"
        f"RUBRIC\n{rubric}\n\n"
        f"EVIDENCE ROWS — the only facts you may use or cite\n{request.evidence.render()}\n\n"
        f"LEARNER ANSWER ({request.answer_words} words)\n{request.answer.strip()}\n\n"
        f"Critique this answer. Cite evidence rows as [E1]. Stay under {request.word_limit} words."
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT.replace("{limit}", str(request.word_limit))},
        {"role": "user", "content": user},
    ]


def prompt_text(request: Request) -> str:
    return "\n\n".join(m["content"] for m in build_messages(request))


def prompt_sha(request: Request) -> str:
    return hashlib.sha256(prompt_text(request).encode("utf-8")).hexdigest()[:12]


# --------------------------------------------------------------------------- #
# Guardrails on the returned text
# --------------------------------------------------------------------------- #
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_CITATION = re.compile(r"\[([A-Z]\d+)\]")


@dataclass(frozen=True)
class Guardrails:
    citations: tuple[str, ...] = ()
    unknown_citations: tuple[str, ...] = ()
    unsupported_numbers: tuple[str, ...] = ()
    over_limit: bool = False
    notes: tuple[str, ...] = ()

    @property
    def clean(self) -> bool:
        return not (self.unknown_citations or self.unsupported_numbers or self.over_limit)

    def render(self) -> list[str]:
        out = list(self.notes)
        if self.unknown_citations:
            out.append("Dropped citations to rows that were never supplied: "
                       + ", ".join(self.unknown_citations))
        if self.unsupported_numbers:
            out.append("Numbers not present in the answer, rubric or evidence: "
                       + ", ".join(self.unsupported_numbers))
        if self.over_limit:
            out.append("The critique exceeded the word limit.")
        return out


def _allowed_text(request: Request) -> str:
    parts = [request.task, request.answer, request.evidence.values(), request.audience]
    parts += [f"{p.code} {p.label} {p.why}" for p in request.rubric]
    return "\n".join(parts)


def validate(text: str, request: Request, word_limit: int | None = None) -> Guardrails:
    """Check citations and figures against what was actually supplied."""
    limit = request.word_limit if word_limit is None else word_limit
    known = set(request.evidence.ids)
    cited = tuple(dict.fromkeys(_CITATION.findall(text)))
    unknown = tuple(c for c in cited if c not in known)

    allowed_numbers = {n.replace(",", ".") for n in _NUMBER.findall(_allowed_text(request))}
    seen = []
    for raw in _NUMBER.findall(text):
        norm = raw.replace(",", ".")
        if norm not in allowed_numbers and norm not in seen:
            seen.append(norm)

    over = len(text.split()) > limit * 2  # generous: the limit is guidance for prose
    return Guardrails(citations=tuple(c for c in cited if c in known),
                      unknown_citations=unknown,
                      unsupported_numbers=tuple(seen),
                      over_limit=over)


# --------------------------------------------------------------------------- #
# Transport
# --------------------------------------------------------------------------- #
class ProviderError(RuntimeError):
    """A provider call failed. Messages never include the key."""


def _post_json(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:  # pragma: no cover - network dependent
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:300]
        except Exception:  # noqa: BLE001 - best effort only
            detail = ""
        raise ProviderError(f"HTTP {exc.code} from {url.split('?')[0]} {detail}".strip()) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:  # pragma: no cover
        raise ProviderError(f"could not reach {url.split('?')[0]}: {exc}") from exc


def _call_openai(cfg: Settings, messages: list[dict]) -> str:
    payload = {"model": cfg.model, "messages": messages,
               "max_tokens": cfg.max_tokens, "temperature": 0}
    data = _post_json(f"{cfg.base_url}/chat/completions",
                      {"Authorization": f"Bearer {cfg.api_key}"}, payload, cfg.timeout)
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderError("unexpected response shape from the provider") from exc


def _call_anthropic(cfg: Settings, messages: list[dict]) -> str:
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    turns = [m for m in messages if m["role"] != "system"]
    payload = {"model": cfg.model, "system": system, "messages": turns,
               "max_tokens": cfg.max_tokens, "temperature": 0}
    data = _post_json(f"{cfg.base_url}/messages",
                      {"x-api-key": cfg.api_key, "anthropic-version": "2023-06-01"},
                      payload, cfg.timeout)
    try:
        blocks = data["content"]
        return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
    except (KeyError, TypeError) as exc:
        raise ProviderError("unexpected response shape from the provider") from exc


def transport(cfg: Settings, messages: list[dict]) -> str:
    if cfg.provider.style == "anthropic":
        return _call_anthropic(cfg, messages)
    return _call_openai(cfg, messages)


# --------------------------------------------------------------------------- #
# Critique
# --------------------------------------------------------------------------- #
@dataclass
class Critique:
    """The result the UI renders and the export records."""

    status: str                     # "ok" | "refused" | "disabled" | "error"
    reason: str = ""
    strengths: list[str] = field(default_factory=list)
    gaps: list[dict] = field(default_factory=list)
    next_step: str = ""
    citations: tuple[str, ...] = ()
    guardrails: Guardrails = Guardrails()
    disclosure: str = ""
    provider: str = ""
    model: str = ""
    prompt_version: str = PROMPT_VERSION
    prompt_sha: str = ""
    raw: str = ""
    elapsed_ms: int = 0

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def warnings(self) -> list[str]:
        return self.guardrails.render()


def _parse(raw: str) -> dict:
    """Accept strict JSON, a fenced block, or (last resort) prose."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(text[start:end + 1])
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    return {"verdict": "critique", "strengths": [text[:600]] if text else [],
            "gaps": [], "next_step": "", "citations": []}


def disclosure(cfg: Settings, request: Request, when: str | None = None,
               human_review: str = "required — accept, edit or reject each point") -> str:
    """The ELEVATE-GenAI-style block that must accompany any AI-assisted artefact."""
    stamp = when or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows = ", ".join(request.evidence.ids) or "none"
    return (
        "---\n"
        "**AI-assisted content — disclosure**\n\n"
        f"- **Tool:** MA Workbench AI critique (prompt `{PROMPT_VERSION}`, "
        f"sha256 `{prompt_sha(request)}`)\n"
        f"- **Provider / model:** {cfg.provider.label} / `{cfg.model}`\n"
        f"- **Generated:** {stamp}\n"
        f"- **Evidence supplied:** {len(request.evidence)} sourced row(s) "
        f"({rows}); no other data was sent\n"
        f"- **Human review:** {human_review}\n"
        "- **Deterministic rubric score:** unchanged by this layer — the rules in the "
        "module still decide the score\n\n"
        "_This critique is advisory. It may not add facts and may only cite the evidence "
        "rows listed above._"
    )


def critique(request: Request, cfg: Settings | None = None, *,
             call: "callable | None" = None) -> Critique:
    """Run one critique. Never raises: every failure becomes a status."""
    cfg = cfg or settings()
    sha = prompt_sha(request)

    if not cfg.enabled:
        return Critique(status="disabled", reason=cfg.reason, prompt_sha=sha,
                        provider=cfg.provider.label, model=cfg.model,
                        disclosure=disclosure(cfg, request))

    blocked = insufficient(request)
    if blocked:
        return Critique(status="refused", reason=blocked, prompt_sha=sha,
                        provider=cfg.provider.label, model=cfg.model,
                        disclosure=disclosure(cfg, request))

    messages = build_messages(request)
    started = time.monotonic()
    try:
        raw = (call or transport)(cfg, messages)
    except ProviderError as exc:
        return Critique(status="error", reason=str(exc), prompt_sha=sha,
                        provider=cfg.provider.label, model=cfg.model)
    except Exception as exc:  # noqa: BLE001 - a critique must never break a page
        return Critique(status="error", reason=f"{type(exc).__name__}: {exc}"[:300],
                        prompt_sha=sha, provider=cfg.provider.label, model=cfg.model)
    elapsed = int((time.monotonic() - started) * 1000)

    parsed = _parse(raw)
    verdict = str(parsed.get("verdict", "critique")).strip().lower()
    if verdict == "refuse":
        return Critique(status="refused", reason=str(parsed.get("reason", "")).strip()
                        or "The provider declined: the evidence does not support a critique.",
                        prompt_sha=sha, provider=cfg.provider.label, model=cfg.model,
                        raw=raw, elapsed_ms=elapsed, disclosure=disclosure(cfg, request))

    strengths = [str(s).strip() for s in parsed.get("strengths", []) if str(s).strip()][:3]
    gaps = []
    for gap in parsed.get("gaps", [])[:3]:
        if isinstance(gap, dict):
            gaps.append({"rubric_code": str(gap.get("rubric_code", "")).strip(),
                         "comment": str(gap.get("comment", "")).strip()})
        elif str(gap).strip():
            gaps.append({"rubric_code": "", "comment": str(gap).strip()})
    next_step = str(parsed.get("next_step", "")).strip()

    body = " ".join(strengths + [g["comment"] for g in gaps] + [next_step])
    guard = validate(body, request)
    known = set(request.evidence.ids)
    declared_all = tuple(str(c).strip() for c in parsed.get("citations", []) if str(c).strip())
    declared = tuple(c for c in declared_all if c in known)
    declared_unknown = tuple(dict.fromkeys(c for c in declared_all if c not in known))
    if declared_unknown:
        # The provider claimed a row we never supplied. Report it, never resolve it.
        guard = Guardrails(citations=guard.citations,
                           unknown_citations=tuple(dict.fromkeys(
                               guard.unknown_citations + declared_unknown)),
                           unsupported_numbers=guard.unsupported_numbers,
                           over_limit=guard.over_limit, notes=guard.notes)
    citations = tuple(dict.fromkeys(guard.citations + declared))

    return Critique(status="ok", strengths=strengths, gaps=gaps, next_step=next_step,
                    citations=citations, guardrails=guard, raw=raw, elapsed_ms=elapsed,
                    provider=cfg.provider.label, model=cfg.model, prompt_sha=sha,
                    disclosure=disclosure(cfg, request))


def artefact_footer(stored: dict | None) -> str:
    """Disclosure text to append to an exported artefact, or '' when none exists."""
    if not stored or not isinstance(stored, dict):
        return ""
    block = stored.get("disclosure") or ""
    if not block:
        return ""
    return "\n\n" + block.strip() + "\n"


def ledger_entry(result: Critique, task: str) -> dict:
    """Compact, exportable record of one AI-assisted interaction."""
    return {
        "status": result.status,
        "provider": result.provider,
        "model": result.model,
        "prompt_version": result.prompt_version,
        "prompt_sha": result.prompt_sha,
        "citations": list(result.citations),
        "guardrail_warnings": result.warnings(),
        "disclosure": result.disclosure,
        "task": task,
    }
