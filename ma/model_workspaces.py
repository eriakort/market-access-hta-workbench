"""Versioned, validated saved modelling scenarios."""
from __future__ import annotations
import json, re
from datetime import datetime, timezone

VERSION = 1
MODEL_TYPES = {"cost_effectiveness", "markov", "psa", "budget_impact", "partitioned_survival"}
MAX_NAME = 100
MAX_PAYLOAD_BYTES = 500_000

def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def slug(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", str(value).strip().lower()).strip("-")
    if not text:
        raise ValueError("Workspace name must contain letters or numbers.")
    return text[:80]

def validate_workspace(data: dict, expected_model: str | None = None) -> dict:
    if not isinstance(data, dict) or data.get("schema_version") != VERSION:
        raise ValueError("Unsupported modelling workspace schema version.")
    model = data.get("model_type")
    if model not in MODEL_TYPES or (expected_model and model != expected_model):
        raise ValueError("Workspace model type does not match the selected module.")
    name = str(data.get("name", "")).strip()
    if not name or len(name) > MAX_NAME:
        raise ValueError(f"Workspace name must be 1–{MAX_NAME} characters.")
    payload = data.get("inputs")
    if not isinstance(payload, dict):
        raise ValueError("Workspace inputs must be a JSON object.")
    encoded = json.dumps(payload, allow_nan=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        raise ValueError("Workspace inputs exceed the 500 KB limit.")
    # Round-trip through JSON to reject non-serialisable values and detach caller objects.
    clean = json.loads(encoded)
    workspace_id = str(data.get("workspace_id") or "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{8,80}", workspace_id):
        raise ValueError("Workspace ID is invalid.")
    return {"schema_version": VERSION, "workspace_id": workspace_id,
            "model_type": model, "name": name, "inputs": clean,
            "assumptions": str(data.get("assumptions", ""))[:10000],
            "source_notes": str(data.get("source_notes", ""))[:10000],
            "created_at": str(data.get("created_at") or _now()),
            "updated_at": str(data.get("updated_at") or _now())}

def new_workspace(model_type: str, name: str, inputs: dict,
                  assumptions: str = "", source_notes: str = "") -> dict:
    if model_type not in MODEL_TYPES:
        raise ValueError("Unknown modelling module.")
    import secrets
    now = _now()
    return validate_workspace({"schema_version": VERSION, "workspace_id": secrets.token_urlsafe(12),
        "model_type": model_type, "name": name, "inputs": inputs,
        "assumptions": assumptions, "source_notes": source_notes,
        "created_at": now, "updated_at": now})

def export_workspace(workspace: dict) -> str:
    return json.dumps(validate_workspace(workspace), indent=2, ensure_ascii=False, allow_nan=False)

def import_workspace(raw: str | bytes, expected_model: str | None = None) -> dict:
    if isinstance(raw, bytes):
        if len(raw) > MAX_PAYLOAD_BYTES + 25000:
            raise ValueError("Workspace file is too large.")
        raw = raw.decode("utf-8")
    if len(raw.encode("utf-8")) > MAX_PAYLOAD_BYTES + 25000:
        raise ValueError("Workspace file is too large.")
    return validate_workspace(json.loads(raw), expected_model)
