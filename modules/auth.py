"""Streamlit Secrets authentication with signed server-side session claims."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from collections.abc import Mapping
from pathlib import Path
from typing import Any, MutableMapping

import streamlit as st

ROLES = {"Viewer", "Developer"}
DEFAULT_ITERATIONS = 600_000


def _auth_config() -> dict[str, Any]:
    try:
        section = st.secrets.get("auth", {})
        return dict(section) if section else {}
    except Exception:
        return {}


def derive_password_hash(password: str, salt_hex: str, iterations: int = DEFAULT_ITERATIONS) -> str:
    salt = bytes.fromhex(salt_hex)
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations).hex()


def make_password_record(password: str, iterations: int = DEFAULT_ITERATIONS) -> dict[str, Any]:
    """Generate a TOML-compatible PBKDF2 record for an administrator setup step."""
    salt_hex = secrets.token_hex(16)
    return {"salt": salt_hex, "iterations": iterations, "password_hash": derive_password_hash(password, salt_hex, iterations)}


def _verify_record(password: str, record: Any) -> bool:
    if not isinstance(record, dict):
        try:
            record = dict(record)
        except (TypeError, ValueError):
            return False
    try:
        salt = str(record["salt"])
        expected = str(record["password_hash"])
        iterations = int(record.get("iterations", DEFAULT_ITERATIONS))
        if iterations < 100_000 or iterations > 2_000_000:
            return False
        actual = derive_password_hash(password, salt, iterations)
    except (KeyError, TypeError, ValueError):
        return False
    return hmac.compare_digest(actual, expected)


def authenticate(username: str, password: str, session_state: MutableMapping[str, Any]) -> bool:
    config = _auth_config()
    users = config.get("users", {})
    signing_key = config.get("session_signing_key")
    if not isinstance(users, Mapping) or not isinstance(signing_key, str) or len(signing_key) < 32:
        return False
    requested_name = username.strip()
    record = next((entry for name, entry in users.items() if str(name).casefold() == requested_name.casefold()), None)
    if not requested_name or not password or record is None:
        return False
    try:
        user = dict(record)
    except (TypeError, ValueError):
        return False
    role = user.get("role")
    if role not in ROLES or not _verify_record(password, user):
        return False
    canonical_username = next(str(name) for name in users if str(name).casefold() == requested_name.casefold())
    session_state["auth_username"] = canonical_username
    session_state["auth_role"] = role
    session_state["auth_signature"] = _sign(canonical_username, role, signing_key)
    return True


def _sign(username: str, role: str, signing_key: str) -> str:
    message = f"retaileye-session-v1:{username}:{role}".encode("utf-8")
    return hmac.new(signing_key.encode("utf-8"), message, hashlib.sha256).hexdigest()


def current_role(session_state: MutableMapping[str, Any] | None = None) -> str | None:
    state = st.session_state if session_state is None else session_state
    username = state.get("auth_username")
    role = state.get("auth_role")
    signature = state.get("auth_signature")
    key = _auth_config().get("session_signing_key")
    if not username or role not in ROLES or not isinstance(signature, str) or not isinstance(key, str):
        return None
    expected = _sign(str(username), str(role), key)
    return str(role) if hmac.compare_digest(signature, expected) else None


def is_developer(session_state: MutableMapping[str, Any] | None = None) -> bool:
    return current_role(session_state) == "Developer"


def logout(session_state: MutableMapping[str, Any] | None = None) -> None:
    state = st.session_state if session_state is None else session_state
    for key in ("auth_username", "auth_role", "auth_signature"):
        state.pop(key, None)


def _submit_login() -> None:
    username = str(st.session_state.get("login_username", ""))
    password = str(st.session_state.get("login_password", ""))
    if authenticate(username, password, st.session_state):
        st.session_state.pop("login_error", None)
    else:
        config = _auth_config()
        st.session_state["login_error"] = (
            "not_configured" if not config.get("users") or not config.get("session_signing_key") else "invalid"
        )
    # Do not keep the clear-text password in session state after verification.
    st.session_state.pop("login_password", None)


def render_login() -> None:
    st.image(str(Path(__file__).resolve().parents[1] / "assets" / "logo.png"), width=84)
    st.title("RetailEye")
    st.markdown("<p class='muted'>Sign in to view incident activity.</p>", unsafe_allow_html=True)
    with st.form("retaileye_login", clear_on_submit=False):
        st.text_input("Username", autocomplete="username", key="login_username")
        st.text_input("Password", type="password", autocomplete="current-password", key="login_password")
        st.form_submit_button("Login", type="primary", width="stretch", on_click=_submit_login)
    if current_role() is not None:
        st.rerun()
    if st.session_state.get("login_error") == "not_configured":
        st.error("Login is not configured. The administrator must add the RetailEye auth settings to Streamlit Secrets.")
    elif st.session_state.get("login_error") == "invalid":
        st.error("Incorrect username or password.")
