import json
from pathlib import Path
import streamlit as st
from modules.ui import render_workspace_header

CONFIG=Path(__file__).resolve().parents[1]/"config"/"settings.json"

def render_settings():
    render_workspace_header("Settings")
    st.markdown('<div class="eyebrow">Preferences · local configuration</div>',unsafe_allow_html=True)
    st.title("Settings")
    st.markdown('<p class="muted">Manage local storage preferences and application information.</p>',unsafe_allow_html=True)
    try: saved=json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError,ValueError): saved={}
    left,right=st.columns(2,gap="large")
    with left:
        st.markdown('<div class="panel-title">Storage preferences</div>',unsafe_allow_html=True)
        evidence=st.text_input("Evidence storage directory",saved.get('evidence_directory','uploads/evidence'))
        keep=st.checkbox("Keep uploaded footage for this session",value=saved.get('keep_uploads',False))
    with right:
        st.markdown('<div class="panel-title">Application</div><div class="muted">RetailEye academic prototype<br><br>Current development phase: <b style="color:#26332F">Phase 2 · Recorded video</b></div>',unsafe_allow_html=True)
    if st.button("Save settings",type="primary"):
        payload={'evidence_directory':evidence,'keep_uploads':keep}
        CONFIG.parent.mkdir(exist_ok=True); CONFIG.write_text(json.dumps(payload,indent=2),encoding="utf-8")
        st.session_state.settings=payload; st.success("Settings saved locally.")
