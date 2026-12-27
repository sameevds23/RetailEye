from pathlib import Path
import streamlit as st
from modules.auth import current_role, logout, render_login
from modules.local_video import initialize_video_session
from pages.dashboard import render_dashboard
from pages.monitor import render_monitor
from pages.incidents import render_incidents
from pages.settings import render_settings

ROOT = Path(__file__).parent
st.set_page_config(page_title="RetailEye | Retail monitoring", page_icon="◉", layout="wide", initial_sidebar_state="expanded")


def _logout_and_reset_navigation():
    logout()
    st.session_state["main_navigation"] = "Dashboard"

def load_css():
    st.markdown("""<style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Space+Grotesk:wght@400;500;600;700&display=swap');
    :root { --ink:#26332F; --muted:#78827C; --line:#E5E9E3; --sage:#789B82; --soft:#EAF1E9; }
    html, body, [class*="css"] { font-family:'Space Grotesk',sans-serif; color:var(--ink); }
    .stApp {background:#F7F7F2;} [data-testid="stSidebar"] {background:#fff;border-right:1px solid var(--line)}
    [data-testid="stSidebar"] > div {padding-top:1rem}
    [data-testid="stMainBlockContainer"] {padding-top:1.1rem;padding-bottom:2rem}
    h1 {font-size:2.05rem!important;letter-spacing:-.045em!important;font-weight:600!important;color:#26332F}
    h2,h3 {letter-spacing:-.025em!important;color:#26332F}
    .eyebrow {font:500 11px 'IBM Plex Mono',monospace;text-transform:uppercase;letter-spacing:.11em;color:#78827C;margin-bottom:8px}
    .brand {display:flex;align-items:center;gap:13px;padding:2px 0 22px}.brand img {width:58px;height:58px;flex:0 0 58px}.brand-name {font-size:27px;line-height:1.05;font-weight:700;letter-spacing:-.06em;color:#26332F}.brand-tag {font:10px 'IBM Plex Mono',monospace;color:#78827C;letter-spacing:.08em;margin-top:5px}
    .workspace-header {display:flex;justify-content:space-between;align-items:center;padding:3px 0 11px;margin-bottom:19px;border-bottom:1px solid #E5E9E3}
    .workspace-identity {font-size:12px;font-weight:600;letter-spacing:.025em;color:#26332F}
    .workspace-label {font:10px 'IBM Plex Mono',monospace;letter-spacing:.09em;color:#78827C}
    .metric-card,.panel {background:#fff;border:1px solid #E5E9E3;border-radius:10px;padding:18px 19px;box-shadow:0 2px 8px rgba(38,51,47,.025)}
    .metric-label {font-size:12px;color:#78827C}.metric-value {font-size:29px;font-weight:600;letter-spacing:-.05em;margin:5px 0 1px}.metric-foot {font-size:11px;color:#78827C}
    .panel-title {font-size:15px;font-weight:600;margin-bottom:14px}.muted {color:#78827C;font-size:13px}.mono {font:11px 'IBM Plex Mono',monospace;color:#78827C}
    .status {display:inline-block;border-radius:20px;padding:4px 9px;font-size:11px;font-weight:600}.pending {background:#FBF1DD;color:#9A7028}.reviewed {background:#EAF1E9;color:#54785D}.dismissed {background:#EFF1EE;color:#65716A}
    .stButton>button {border-radius:7px;border:1px solid #E5E9E3;color:#26332F;background:white;font-weight:500;min-height:2.35rem}.stButton>button:hover {border-color:#789B82;color:#507459;background:#F5F8F4}
    div[data-testid="stMetric"] {background:#fff;border:1px solid #E5E9E3;border-radius:10px;padding:15px 18px}
    [data-testid="stMetricLabel"] {font-size:12px;color:#78827C} [data-testid="stMetricValue"] {font-size:28px}
    .stTabs [data-baseweb="tab-list"] {gap:20px}.stTabs [data-baseweb="tab"] {padding-left:3px;padding-right:3px}
    .stProgress > div > div {background:#789B82}
    [data-testid="stFileUploader"] {background:#fff;border:1px dashed #B8C8BA;border-radius:9px;padding:14px}
    .note {padding:12px 14px;border-radius:8px;background:#EAF1E9;color:#4D6D55;font-size:13px;border:1px solid #D8E5D8}
    .alert-note {padding:13px 14px;border-radius:8px;background:#F7F7F2;color:#78827C;font-size:13px;border:1px solid #E5E9E3}
    @media(max-width:850px) {
      [data-testid="stHorizontalBlock"] {flex-wrap:wrap;gap:.8rem}
      [data-testid="stHorizontalBlock"] > [data-testid="column"] {min-width:min(100%,290px)!important;flex:1 1 290px!important}
      .brand-name {font-size:24px}
    }
    </style>""", unsafe_allow_html=True)

load_css()
role = current_role()
if role is None:
    render_login()
    st.stop()

if "settings" not in st.session_state:
    st.session_state.settings = {}
if "zones" not in st.session_state:
    st.session_state.zones = []
st.session_state.setdefault("main_navigation", "Dashboard")
if role == "Developer":
    initialize_video_session(st.session_state)

ALL_NAV_ICONS = {
    "Dashboard": "dashboard",
    "Monitor": "videocam",
    "Incidents": "layers",
    "Settings": "settings",
}

with st.sidebar:
    st.markdown('<div class="brand"><img src="data:image/png;base64,'+__import__('base64').b64encode((ROOT/"assets"/"logo.png").read_bytes()).decode()+'"><div><div class="brand-name">RetailEye</div><div class="brand-tag">RETAIL MONITORING</div></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="eyebrow">Workspace</div>', unsafe_allow_html=True)
    allowed_pages = ["Dashboard", "Incidents"] if role == "Viewer" else list(ALL_NAV_ICONS)
    if st.session_state.get("main_navigation") not in allowed_pages:
        st.session_state["main_navigation"] = "Dashboard"
    page = st.radio(
        "Navigation",
        allowed_pages,
        format_func=lambda label: f":material/{ALL_NAV_ICONS[label]}: {label}",
        key="main_navigation",
        label_visibility="collapsed",
    )
    st.markdown(f'<div class="mono" style="padding:12px 2px 8px">SIGNED IN · {role.upper()}</div>', unsafe_allow_html=True)
    st.button("Logout", key="logout", width="stretch", on_click=_logout_and_reset_navigation)

{"Dashboard": render_dashboard, "Monitor": render_monitor, "Incidents": render_incidents, "Settings": render_settings}[page]()
