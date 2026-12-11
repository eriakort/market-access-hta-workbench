import base64
import hashlib

from ma.auth import pkce_challenge, valid_password, valid_username
from ma.account_data import serialise_progress


def test_username_validation_bounds_and_characters():
    assert valid_username("heor_learner-1")
    assert not valid_username("ab")
    assert not valid_username("this_username_is_far_too_long_for_the_profile")
    assert not valid_username("name with spaces")
    assert not valid_username("name@domain.com")


def test_password_requires_minimum_length():
    assert valid_password("a-secure-passphrase")
    assert not valid_password("short")


def test_pkce_challenge_uses_sha256_and_base64url_without_padding():
    verifier = "a-long-random-verifier-value-for-the-test"
    expected = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    assert pkce_challenge(verifier) == expected
    assert "=" not in pkce_challenge(verifier)


def test_progress_serialization_converts_sets_and_preserves_json_sections():
    payload = serialise_progress({
        "training": {"2", "1"},
        "entry": set(),
        "academy_completed": {"graduate:1"},
        "cases": {"case-a": [{"scores": {"quality": 4}}]},
        "tests": [{"score": 8}],
    })
    assert payload["training"] == ["1", "2"]
    assert payload["entry"] == []
    assert payload["academy_completed"] == ["graduate:1"]
    assert payload["cases"]["case-a"][0]["scores"]["quality"] == 4
    assert payload["tests"] == [{"score": 8}]


def test_pkce_transaction_is_one_time_and_has_session_fallback(monkeypatch):
    import threading
    import ma.auth as auth
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string("import streamlit as st")
    at.run()
    monkeypatch.setattr(auth, "_oauth_transaction_store", lambda: {
        "items": {}, "lock": threading.Lock()
    })
    state_id, verifier = auth._new_pkce_transaction("oauth")
    assert state_id
    assert auth._consume_pkce_transaction(state_id)["verifier"] == verifier
    try:
        auth._consume_pkce_transaction(state_id)
        assert False, "transaction should only be consumable once"
    except auth.AuthError as exc:
        assert "unavailable or expired" in str(exc)


def test_pkce_transaction_falls_back_to_same_session_copy(monkeypatch):
    import threading
    import ma.auth as auth
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string("import streamlit as st")
    at.run()
    store = {"items": {}, "lock": threading.Lock()}
    monkeypatch.setattr(auth, "_oauth_transaction_store", lambda: store)
    state_id, verifier = auth._new_pkce_transaction("oauth")
    # Simulate a resource-cache miss while the Streamlit session remains alive.
    store["items"].clear()
    assert auth._consume_pkce_transaction(state_id)["verifier"] == verifier
