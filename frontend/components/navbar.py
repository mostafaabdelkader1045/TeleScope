import streamlit as st
from streamlit_option_menu import option_menu

def render_navbar():
    # اللوجو SVG بنفس الهوية البصرية اللي اعتمدناها
    logo_html = """
    <div style="display:flex; flex-direction:column; align-items:flex-start; direction:ltr; line-height:1.1;">
        <div style="display:flex; align-items:center; font-family:'Inter', sans-serif; font-weight:900; font-size:1.55rem; letter-spacing:0.5px; color:#171A53;">
            <span>TELESC</span>
            <span style="display:inline-flex; align-items:center; justify-content:center; width:26px; height:26px; background:#171A53; border-radius:50%; margin:0 2px;">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M5 12.55a11 11 0 0 1 14.08 0"></path>
                    <path d="M8.53 16.11a6 6 0 0 1 6.95 0"></path>
                    <line x1="12" y1="20" x2="12.01" y2="20"></line>
                </svg>
            </span>
            <span>PE</span>
        </div>
        <span style="font-size:0.68rem; color:#475569; font-weight:600; margin-top:2px;">
            Seeing Telecom Through Your Experience.
        </span>
    </div>
    """

    status_html = """
    <div style="display:flex; justify-content:flex-end; align-items:center; height:100%; padding-top:6px;">
        <div class="status-badge">
            <span class="status-dot"></span>
            <span>4 شركات • 306 باقة</span>
        </div>
    </div>
    """

    # تقسيمة الشريط العلوي (اللوجو - القوائم - شارة الحالة)
    col_logo, col_nav, col_status = st.columns([2.1, 6.4, 1.5])

    with col_logo:
        st.markdown(logo_html, unsafe_allow_html=True)

    with col_nav:
        selected = option_menu(
            menu_title=None,
            options=[
                "المستشار الذكي",
                "نظرة عامة والداشبورد",
                "مستكشف الباقات",
                "نبض العملاء",
                "مقارنة الشركات",
            ],
            icons=["stars", "bar-chart-line", "search", "chat-square-text", "arrow-left-right"],
            orientation="horizontal",
            styles={
                "container": {
                    "padding": "4px !important",
                    "background-color": "#FFFFFF",
                    "border": "1px solid #E2E8F0",
                    "border-radius": "14px",
                },
                "icon": {"font-size": "14px"},
                "nav-link": {
                    "font-size": "13.5px",
                    "font-family": "Cairo, sans-serif",
                    "font-weight": "700",
                    "color": "#334155",
                    "text-align": "center",
                    "margin": "0px 3px",
                    "padding": "8px 10px",
                    "border-radius": "10px",
                    "white-space": "nowrap",
                },
                "nav-link-selected": {
                    "background-color": "#171A53",
                    "color": "#FFFFFF",
                },
            },
        )

    with col_status:
        st.markdown(status_html, unsafe_allow_html=True)

    st.markdown("<hr style='margin: 8px 0 20px 0; border: none; border-top: 1px solid #E2E8F0;'>", unsafe_allow_html=True)
    return selected