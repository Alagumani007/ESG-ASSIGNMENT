"""Entry point: streamlit run app.py"""
import hmac, os
import streamlit as st
import config
from frontend.dashboard import PAGES

st.set_page_config(page_title="ESG Intelligence Platform", page_icon="🌿", layout="wide")
st.markdown(f"<style>{(config.ROOT / 'frontend' / 'styles.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
password = os.getenv("APP_PASSWORD", "")      # set this on a public deployment
if password and not st.session_state.get("signed_in"):
    entered = st.text_input("Password", type="password")
    if not hmac.compare_digest(entered.encode(), password.encode()):
        st.stop()
    st.session_state["signed_in"] = True
st.sidebar.markdown("## 🌿 ESG Intelligence")
page = st.sidebar.radio("Navigate", list(PAGES), label_visibility="collapsed")
PAGES[page]()
