"""Shared test setup: make the repo root importable and import the app module once.

Importing app.py runs the Streamlit script in "bare mode" (no browser, no server).
That is enough to test the pure calculation functions it defines.
"""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import app  # noqa: E402,F401


def navigate(at, key):
    """Open a module the way a user does: click its button in the sidebar."""
    return at.button(key=f"nav_{key}").click().run()
