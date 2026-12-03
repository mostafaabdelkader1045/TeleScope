import streamlit as st
from pathlib import Path
from components.navbar import render_navbar
from views.recommender import render_recommender
from views.overview import render_overview
from views.explorer import render_explorer
from views.sentiment import render_sentiment
from views.compare import render_compare

st.set_page_config(
    page_title="TELESCOPE | ذكاء سوق الاتصالات المصري",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

css_path = Path("assets/style.css")
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

current_page = render_navbar()

if current_page == "المستشار الذكي":
    render_recommender()
elif current_page == "نظرة عامة والداشبورد":
    render_overview()
elif current_page == "مستكشف الباقات":
    render_explorer()
elif current_page == "نبض العملاء":
    render_sentiment()
elif current_page == "مقارنة الشركات":
    render_compare()