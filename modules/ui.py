"""Shared presentation helpers for the Streamlit pages."""
import streamlit as st


def render_workspace_header(section: str) -> None:
    """Render the compact identity strip shared by all four workspace pages."""
    st.markdown(
        f'<div class="workspace-header"><span class="workspace-identity">RetailEye <span style="color:#B5BDB7">/</span> {section}</span>'
        '<span class="workspace-label">RETAIL MONITORING</span></div>',
        unsafe_allow_html=True,
    )
