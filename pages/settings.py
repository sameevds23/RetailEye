import streamlit as st
from modules.auth import is_developer
from modules.local_video import clear_selected_video, delete_video_file, load_settings, resolve_video_path, save_settings
from modules.ui import render_workspace_header


def render_settings():
    if not is_developer():
        st.error("Developer access is required to open Settings.")
        return
    render_workspace_header("Settings")
    st.markdown('<div class="eyebrow">Preferences · local configuration</div>', unsafe_allow_html=True)
    st.title("Settings")
    st.markdown('<p class="muted">Manage local storage preferences and application information.</p>', unsafe_allow_html=True)
    saved = load_settings()
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown('<div class="panel-title">Storage preferences</div>', unsafe_allow_html=True)
        evidence = st.text_input("Evidence storage directory", saved.get("evidence_directory", "uploads/evidence"))
        keep = st.checkbox("Keep uploaded footage on this device", value=saved.get("keep_uploads", False), key="settings_keep_uploads")
    with right:
        st.markdown('<div class="panel-title">Application</div><div class="muted">RetailEye recorded video monitoring and incident review.</div>', unsafe_allow_html=True)
    if st.button("Save settings", type="primary"):
        payload = {"evidence_directory": evidence, "keep_uploads": keep}
        current_path = st.session_state.get("video_path")
        selected_path = current_path or saved.get("selected_video_path")
        selected_name = (st.session_state.get("video_meta") or {}).get("name") or saved.get("selected_video_name")
        path = resolve_video_path(selected_path) if selected_path else None
        if path is not None and path.is_file() and (keep or current_path):
            payload["selected_video_path"] = selected_path
            payload["selected_video_name"] = selected_name or path.name
        elif selected_path:
            if not keep and not current_path:
                delete_video_file(selected_path)
            clear_selected_video(payload, selected_path)
            if path is None or not path.is_file():
                st.warning("The selected recording is unavailable, so its saved reference was cleared.")
        save_settings(payload)
        st.session_state.settings = payload
        st.success("Settings saved locally.")
