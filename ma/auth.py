"""Supabase Auth for the Streamlit Market Access Workbench.

Only the public/publishable key is used by this application. User access tokens
are sent with every database request and Postgres RLS enforces ownership.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import logging
import os
import uuid
import secrets
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

import streamlit as st


DEFAULT_SUPABASE_URL = "https://yhzefqoplunmseuwcwku.supabase.co"
DEFAULT_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_LaLZJVCagHcuBM2G3ZtFxQ_rzUM_FwS"
SESSION_KEY = "ma_auth_session"
_OAUTH_TRANSACTIONS_KEY = "ma_oauth_transactions"
_LOGGER = logging.getLogger(__name__)


class AuthError(RuntimeError):
    """Safe, user-displayable authentication or database error."""


def valid_username(value: str) -> bool:
    value = str(value or "").strip()
    return 3 <= len(value) <= 32 and value.replace("_", "").replace("-", "").isalnum()


def valid_password(value: str) -> bool:
    return len(str(value or "")) >= 10


def pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _setting(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value:
        return value
    try:
        value = st.secrets.get(name, default)
        if value:
            return str(value)
        section = st.secrets.get("supabase", {})
        return str(section.get(name.lower().replace("supabase_", ""), default))
    except Exception:
        return default


def settings() -> dict:
    return {
        "url": _setting("SUPABASE_URL", DEFAULT_SUPABASE_URL).rstrip("/"),
        "key": _setting("SUPABASE_PUBLISHABLE_KEY", DEFAULT_SUPABASE_PUBLISHABLE_KEY),
        "app_url": _setting("MARKET_ACCESS_APP_URL", "https://market-access-hta-workbench-yxtldh6qucvmvxgytrh2b2.streamlit.app").rstrip("/"),
    }


def _request(method: str, path: str, payload: dict | None = None,
             token: str | None = None, prefer: str | None = None):
    cfg = settings()
    if not cfg["url"] or not cfg["key"]:
        raise AuthError("Supabase URL and publishable key are required.")
    headers = {
        "apikey": cfg["key"],
        "Accept": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    else:
        headers["Authorization"] = f"Bearer {cfg['key']}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    if prefer:
        headers["Prefer"] = prefer
    request = Request(f"{cfg['url']}{path}", data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=20) as response:
            raw = response.read()
            if not raw:
                return None
            return json.loads(raw.decode("utf-8"))
    except HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8"))
            code = str(detail.get("code") or detail.get("error_code") or "")
            message = detail.get("msg") or detail.get("message") or detail.get("error_description") or detail.get("error")
        except Exception:
            code, message = "", None
        if code == "email_not_confirmed" or "email not confirmed" in str(message or "").lower():
            message = "Your email address has not been confirmed. Open the confirmation email and follow its link, then return here to sign in."
        elif code == "invalid_credentials" or "invalid login credentials" in str(message or "").lower():
            message = "Email or password was not accepted. Check the email address and password. If you registered recently, confirm your email first or use password recovery."
        elif "provider is not enabled" in str(message or "").lower():
            message = "This sign-in provider is not enabled for the Workbench yet. Use email/password or Continue as guest, or ask the administrator to finish provider setup."
        raise AuthError(str(message or f"Supabase request failed ({exc.code}).")) from None
    except (URLError, TimeoutError, OSError):
        raise AuthError("Could not reach Supabase. Check the connection and try again.") from None
    except json.JSONDecodeError:
        raise AuthError("Supabase returned an unreadable response.") from None


def rest_request(method: str, path: str, payload: dict | None = None,
                 prefer: str | None = None):
    """Call PostgREST using the signed-in user's JWT (never a service key)."""
    session = st.session_state.get(SESSION_KEY) or {}
    token = session.get("access_token")
    if not token:
        raise AuthError("Please sign in again to continue.")
    return _request(method, path, payload=payload, token=token, prefer=prefer)


def _store_session(data: dict) -> None:
    if not isinstance(data, dict) or not data.get("access_token") or not data.get("refresh_token"):
        raise AuthError("Authentication did not return a complete session.")
    data = dict(data)
    if not data.get("expires_at"):
        data["expires_at"] = int(time.time()) + int(data.get("expires_in", 3600))
    st.session_state[SESSION_KEY] = data


def _refresh_session() -> bool:
    session = st.session_state.get(SESSION_KEY) or {}
    refresh_token = session.get("refresh_token")
    if not refresh_token:
        return False
    try:
        data = _request("POST", "/auth/v1/token?grant_type=refresh_token",
                        payload={"refresh_token": refresh_token})
        _store_session(data)
        return True
    except AuthError:
        st.session_state.pop(SESSION_KEY, None)
        return False


@st.cache_resource
def _oauth_transaction_store():
    """Short-lived PKCE transactions shared across Streamlit sessions."""
    return {"items": {}, "lock": threading.Lock()}


def _new_pkce_transaction(flow: str) -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    state_id = secrets.token_urlsafe(32)
    store = _oauth_transaction_store()
    now = time.time()
    transaction = {"verifier": verifier, "flow": flow, "expires_at": now + 900}
    with store["lock"]:
        expired = [key for key, value in store["items"].items() if value["expires_at"] <= now]
        for key in expired:
            store["items"].pop(key, None)
        store["items"][state_id] = transaction
    # Secondary same-session copy; the shared cache remains the primary store.
    st.session_state.setdefault(_OAUTH_TRANSACTIONS_KEY, {})[state_id] = transaction
    return state_id, verifier


def _consume_pkce_transaction(state_id: str) -> dict:
    store = _oauth_transaction_store()
    with store["lock"]:
        transaction = store["items"].pop(state_id, None)
    session_transactions = st.session_state.get(_OAUTH_TRANSACTIONS_KEY, {})
    if transaction is None:
        transaction = session_transactions.pop(state_id, None)
    else:
        session_transactions.pop(state_id, None)
    if not transaction or transaction["expires_at"] <= time.time():
        _LOGGER.warning("OAuth transaction unavailable or expired (state omitted)")
        raise AuthError(
            "The sign-in callback reached the app, but its temporary PKCE transaction "
            "is unavailable or expired. This can happen if the app restarted during sign-in. "
            "Please start Google sign-in again."
        )
    return transaction


def _exchange_oauth_code(code: str, state_id: str) -> None:
    transaction = _consume_pkce_transaction(state_id)
    data = _request(
        "POST",
        "/auth/v1/token?grant_type=pkce",
        payload={"auth_code": code, "code_verifier": transaction["verifier"]},
    )
    _store_session(data)
    if transaction["flow"] == "recovery":
        st.session_state["ma_password_recovery"] = True
    try:
        st.query_params.clear()
    except Exception:
        pass

def _oauth_url(provider: str, scopes: str) -> str:
    state_id, verifier = _new_pkce_transaction("oauth")
    cfg = settings()
    redirect_to = f"{cfg['app_url']}?ma_oauth_state={state_id}"
    query = urlencode({
        "provider": provider,
        "redirect_to": redirect_to,
        "code_challenge": pkce_challenge(verifier),
        "code_challenge_method": "s256",
        "scopes": scopes,
    })
    return f"{cfg['url']}/auth/v1/authorize?{query}"

def _set_profile(user: dict, username: str, display_name: str = "") -> None:
    user_id = user.get("id")
    if not user_id:
        raise AuthError("The authenticated user profile is incomplete.")
    rest_request(
        "POST",
        "/rest/v1/ma_profiles?on_conflict=user_id",
        {"user_id": user_id, "username": username.strip() or None,
         "display_name": display_name.strip() or None},
        prefer="resolution=merge-duplicates,return=representation",
    )


def _profile(user_id: str) -> dict | None:
    rows = rest_request(
        "GET",
        f"/rest/v1/ma_profiles?select=username,display_name&user_id=eq.{user_id}",
    )
    return rows[0] if rows else None



def initialise_guest_session() -> None:
    """Start an isolated, session-only guest workspace without creating an Auth user."""
    from ma.progress import empty_progress

    progress = empty_progress()
    progress.update({"training": set(), "entry": set(), "academy_completed": set()})
    st.session_state["ma_guest_mode"] = True
    st.session_state.pop(SESSION_KEY, None)
    st.session_state["ma_data_owner"] = "guest"
    st.session_state["persistent_progress"] = progress
    st.session_state["academy_completed"] = set()
    st.session_state["heor_project_workspaces"] = {}
    st.session_state["heor_project_workspaces_saved"] = {}


def _guest_user() -> dict:
    """Render guest-session controls and return a non-authenticated guest identity."""
    with st.sidebar:
        st.markdown("---")
        st.caption("Guest session · not signed in")
        st.info("Your work is temporary and will be lost when this browser session ends. Create an account to save progress across sessions.")
        if st.button("Exit guest mode · Sign in", key="ma_exit_guest", use_container_width=True):
            for key in list(st.session_state.keys()):
                if key.startswith("ma_") or key in (
                    "persistent_progress", "academy_completed",
                    "heor_project_workspaces", "heor_project_workspaces_saved",
                ):
                    st.session_state.pop(key, None)
            st.rerun()
    return {"id": "guest", "is_guest": True, "email": None}


def _render_login() -> None:
    st.title("Market Access HTA Workbench")
    st.subheader("Sign in or create your account")
    st.write("Sign in to save progress and project workspaces to your account, or explore the Workbench as a guest.")
    guest_col, guest_info = st.columns([1, 2])
    with guest_col:
        if st.button("Continue as guest", type="primary", use_container_width=True):
            initialise_guest_session()
            st.rerun()
    with guest_info:
        st.caption("Guest access requires no account. Guest work is kept only in this browser session and is not saved to Supabase.")
    st.divider()
    social1, social2, social3 = st.columns(3)
    providers = [
        (social1, "Continue with Google", "google", "openid email profile"),
        (social2, "Continue with Outlook / Microsoft", "azure", "email"),
        (social3, "Continue with Yahoo", "custom:yahoo", "openid email profile"),
    ]
    for column, label, provider, scopes in providers:
        with column:
            url = _oauth_url(provider, scopes)
            link = (
                '<a href="' + html.escape(url, quote=True) + '" target="_self" '
                'style="display:block;text-align:center;padding:0.65rem 0.4rem;'
                'border:1px solid #CBD5E1;border-radius:8px;text-decoration:none;">'
                + html.escape(label) + '</a>'
            )
            st.markdown(link, unsafe_allow_html=True)
    st.caption("Social sign-in requires the provider credentials to be configured in Supabase. Yahoo is a custom OIDC provider.")
    sign_in, sign_up = st.tabs(["Email sign in", "Create account"])
    with sign_in:
        with st.form("ma_email_sign_in"):
            email = st.text_input("Email address", key="ma_login_email")
            password = st.text_input("Password", type="password", key="ma_login_password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if submitted:
            try:
                session = _request("POST", "/auth/v1/token?grant_type=password",
                                   payload={"email": email.strip(), "password": password})
                _store_session(session)
                st.rerun()
            except AuthError as exc:
                st.error(str(exc))
        with st.expander("Forgot your password?"):
            with st.form("ma_password_reset"):
                reset_email = st.text_input("Account email", key="ma_reset_email")
                reset = st.form_submit_button("Send password reset email")
            if reset:
                try:
                    state_id, verifier = _new_pkce_transaction("recovery")
                    callback = f"{settings()['app_url']}?ma_oauth_state={state_id}"
                    redirect = quote(callback, safe="")
                    _request(
                        "POST", f"/auth/v1/recover?redirect_to={redirect}",
                        payload={"email": reset_email.strip(),
                                 "code_challenge": pkce_challenge(verifier),
                                 "code_challenge_method": "s256"},
                    )
                    st.success("If the account exists, a password-reset email has been sent.")
                except AuthError as exc:
                    st.error(str(exc))
    with sign_up:
        with st.form("ma_create_account"):
            username = st.text_input("Username", max_chars=32)
            display_name = st.text_input("Display name (optional)", max_chars=80)
            email = st.text_input("Email address", key="ma_signup_email")
            password = st.text_input("Password (at least 10 characters)",
                                     type="password", key="ma_signup_password")
            confirm = st.text_input("Confirm password", type="password",
                                    key="ma_signup_confirm")
            submitted = st.form_submit_button("Create account", use_container_width=True)
        if submitted:
            if not username.strip() or len(username.strip()) < 3:
                st.error("Choose a username with at least 3 characters.")
            elif not valid_username(username):
                st.error("Username must be 3–32 characters and use letters, numbers, underscores or hyphens.")
            elif not email.strip() or "@" not in email:
                st.error("Enter a valid email address.")
            elif not valid_password(password):
                st.error("Use a password with at least 10 characters.")
            elif password != confirm:
                st.error("The passwords do not match.")
            else:
                try:
                    result = _request(
                        "POST", "/auth/v1/signup",
                        payload={"email": email.strip(), "password": password,
                                 "data": {"username": username.strip(),
                                          "display_name": display_name.strip()}},
                    )
                    if result and result.get("access_token"):
                        _store_session(result)
                        st.rerun()
                    st.success("Account created. Check your email to confirm the address, then sign in.")
                except AuthError as exc:
                    st.error(str(exc))
    st.caption("Password authentication uses your email address. Your username is your Workbench profile handle.")


def _render_password_update(session: dict) -> None:
    st.title("Set a new password")
    with st.form("ma_set_new_password"):
        password = st.text_input("New password (at least 10 characters)", type="password")
        confirm = st.text_input("Confirm new password", type="password")
        submitted = st.form_submit_button("Update password")
    if submitted:
        if not valid_password(password):
            st.error("Use a password with at least 10 characters.")
        elif password != confirm:
            st.error("The passwords do not match.")
        else:
            try:
                _request("PUT", "/auth/v1/user", payload={"password": password},
                         token=session.get("access_token"))
                st.session_state.pop("ma_password_recovery", None)
                st.success("Password updated. You can continue using the Workbench.")
                st.rerun()
            except AuthError as exc:
                st.error(str(exc))

def _read_oauth_callback_params() -> tuple[str | None, str | None, str | None]:
    """Read callback values defensively without logging authorization secrets."""
    try:
        params = st.query_params
        code = params.get("code")
        state_id = params.get("ma_oauth_state")
        error = params.get("error_description") or params.get("error")
        error_code = params.get("error_code")
        if error_code and not error:
            error = str(error_code)
        return (
            str(code) if code else None,
            str(state_id) if state_id else None,
            str(error) if error else None,
        )
    except Exception:
        _LOGGER.exception("Unable to read OAuth callback query parameters")
        return None, None, None


def require_authenticated_user() -> dict | None:
    """Render the account gate and return the verified user or session-only guest."""
    if st.session_state.get("ma_guest_mode"):
        return _guest_user()

    cfg = settings()
    if not cfg["url"] or not cfg["key"]:
        st.error("Account sign-in is not configured. You can still continue as a guest.")
        _render_login()
        st.stop()

    code, state_id, callback_error = _read_oauth_callback_params()
    if callback_error:
        event_id = uuid.uuid4().hex[:10]
        _LOGGER.warning("OAuth provider returned an error (event_id=%s)", event_id)
        safe_error = callback_error.replace("+", " ")[:300]
        st.error(f"Google sign-in was not completed ({safe_error}). You can retry or continue as a guest.")
        st.caption(f"Reference: {event_id}")
        st.query_params.clear()
    elif code and state_id:
        event_id = uuid.uuid4().hex[:10]
        try:
            _exchange_oauth_code(code, state_id)
            st.rerun()
        except AuthError as exc:
            _LOGGER.warning("OAuth callback exchange failed (event_id=%s): %s", event_id, str(exc)[:240])
            st.error(f"Google sign-in could not be completed: {exc}")
            st.caption(f"Reference: {event_id}")
            st.query_params.clear()
        except Exception:
            _LOGGER.exception("Unexpected OAuth callback failure (event_id=%s)", event_id)
            st.error("Google sign-in encountered an unexpected application error. Please retry or continue as a guest.")
            st.caption(f"Reference: {event_id}")
            st.query_params.clear()
    elif code or state_id:
        event_id = uuid.uuid4().hex[:10]
        missing = "state" if code and not state_id else "authorization code"
        _LOGGER.warning("Incomplete OAuth callback: missing %s (event_id=%s)", missing, event_id)
        st.error(f"Google returned an incomplete sign-in callback (missing {missing}). Please start sign-in again.")
        st.caption(f"Reference: {event_id}")
        st.query_params.clear()

    session = st.session_state.get(SESSION_KEY) or {}
    if session.get("access_token") and int(session.get("expires_at", 0)) <= int(time.time()) + 60:
        _refresh_session()

    session = st.session_state.get(SESSION_KEY) or {}
    user = None
    if session.get("access_token"):
        try:
            user = _request("GET", "/auth/v1/user", token=session["access_token"])
        except AuthError:
            if _refresh_session():
                session = st.session_state.get(SESSION_KEY) or {}
                try:
                    user = _request("GET", "/auth/v1/user", token=session["access_token"])
                except AuthError:
                    user = None
            if user is None:
                st.session_state.pop(SESSION_KEY, None)

    if not user or not user.get("id"):
        _render_login()
        st.stop()

    user_id = user["id"]
    if st.session_state.get("ma_password_recovery"):
        _render_password_update(session)
        st.stop()
    previous_owner = st.session_state.get("ma_data_owner")
    if previous_owner != user_id:
        # A Streamlit session must never carry another account's unsaved data.
        for key in list(st.session_state.keys()):
            if key not in (SESSION_KEY, "module_labels"):
                st.session_state.pop(key, None)
        st.session_state["model_language"] = "R"
        st.session_state["ma_data_owner"] = user_id
        from ma.account_data import load_user_progress, load_project_workspaces
        st.session_state["persistent_progress"] = load_user_progress()
        st.session_state["academy_completed"] = st.session_state["persistent_progress"].get("academy_completed", set())
        st.session_state["heor_project_workspaces"] = load_project_workspaces()
        st.session_state["heor_project_workspaces_saved"] = {}

    try:
        profile = _profile(user_id)
    except AuthError as exc:
        st.error(f"Could not load your account profile: {exc}")
        st.stop()
    if profile is None:
        metadata = user.get("user_metadata") or {}
        with st.sidebar.form("ma_initial_profile"):
            st.markdown("### Complete your profile")
            username = st.text_input("Username", value=str(metadata.get("username", "")), max_chars=32)
            display_name = st.text_input("Display name", value=str(metadata.get("display_name", "")), max_chars=80)
            save = st.form_submit_button("Save profile")
        if save:
            if not valid_username(username):
                st.sidebar.error("Username must be at least 3 characters and use letters, numbers, _ or -.")
            else:
                try:
                    _set_profile(user, username, display_name)
                    st.rerun()
                except AuthError as exc:
                    st.sidebar.error(str(exc))
        st.info("Complete your profile in the sidebar to continue.")
        st.stop()

    with st.sidebar:
        st.markdown("---")
        st.caption("Signed in")
        st.write(profile.get("display_name") or profile.get("username") or user.get("email", "Account"))
        st.caption(user.get("email", ""))
        if st.button("Sign out", key="ma_sign_out", use_container_width=True):
            try:
                _request("POST", "/auth/v1/logout", token=session.get("access_token"))
            except AuthError:
                pass
            for key in list(st.session_state.keys()):
                if key.startswith("ma_") or key in (
                    "persistent_progress", "academy_completed",
                    "heor_project_workspaces", "heor_project_workspaces_saved",
                ):
                    st.session_state.pop(key, None)
            st.rerun()
    return user
