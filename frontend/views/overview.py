import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from services.db_service import get_provider_profiles, COMPANY_COLORS

def render_overview():
    st.markdown('<div class="hero-badge">لوحة التحليلات التنفيذية (Company Intelligence Dashboard)</div>', unsafe_allow_html=True)
    st.markdown('<h1 class="hero-title">نظرة عامة وتحليل أداء الشركات</h1>', unsafe_allow_html=True)
    st.markdown('<p class="hero-subtitle">اختار الشركة عشان تستعرض مؤشرات الأداء، توزيع الباقات، تحليل مشاعر العملاء، ونقاط القوة والتحديات.</p>', unsafe_allow_html=True)

    profiles = get_provider_profiles()
    selected_company = st.radio(
        "اختر شركة الاتصالات:",
        options=list(profiles.keys()),
        horizontal=True,
        label_visibility="collapsed",
    )

    p = profiles[selected_company]
    color = COMPANY_COLORS[selected_company]

    # 1. صف الـ 4 KPI Cards
    k1, k2, k3, k4 = st.columns(4)
    kpis = [
        ("التقييم العام للعملاء", f"{p['overall_rating']} / 5.0", "من نتائج الاستبيان"),
        ("إجمالي الباقات المرصودة", f"{p['total_offers']} باقة", "باقات موبايل وإنترنت منزلي"),
        ("متوسط سعر الجيجا", f"{p['avg_price_gb']} ج.م", "متوسط السوق: 7.0 ج.م"),
        ("نسبة المشاعر الإيجابية", f"{p['positive_sentiment']}%", "من تقييمات Google Play"),
    ]
    for col, (title, val, sub) in zip([k1, k2, k3, k4], kpis):
        with col:
            st.markdown(
                f"""
                <div class="ts-card" style="border-right: 4px solid {color}; padding:16px;">
                    <div style="font-size:0.85rem; color:#64748B; font-weight:700;">{title}</div>
                    <div style="font-size:1.7rem; color:#171A53; font-weight:800; margin:4px 0;">{val}</div>
                    <div style="font-size:0.78rem; color:#475569;">{sub}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # 2. شبكة الـ 4 رسوم بيانية (2x2)
    r1_c1, r1_c2 = st.columns(2)

    # رسم 1: محاور الاستبيان (Bar Chart)
    with r1_c1:
        with st.container(border=True):
            st.markdown("#### تقييم الشركة عبر المحاور الخمسة")
            labels = ["الشبكة", "السعر", "تنوع العروض", "خدمة العملاء", "التطبيق"]
            values = [p["scores"]["network"], p["scores"]["price"], p["scores"]["offers"], p["scores"]["service"], p["scores"]["app"]]
            fig1 = go.Figure(go.Bar(x=labels, y=values, marker_color=color, text=[f"{v}%" for v in values], textposition="auto"))
            fig1.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", yaxis=dict(range=[0, 100]))
            st.plotly_chart(fig1, use_container_width=True)

    # رسم 2: تحليل المشاعر (Donut Chart)
    with r1_c2:
        with st.container(border=True):
            st.markdown("#### توزيع مشاعر العملاء (Sentiment)")
            fig2 = px.pie(
                names=list(p["sentiment_split"].keys()),
                values=list(p["sentiment_split"].values()),
                hole=0.55,
                color=list(p["sentiment_split"].keys()),
                color_discrete_map={"إيجابي": "#10B981", "محايد": "#94A3B8", "سلبي": "#EF4444"},
            )
            fig2.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2, use_container_width=True)

    r2_c1, r2_c2 = st.columns(2)

    # رسم 3: توزيع أنواع الباقات
    with r2_c1:
        with st.container(border=True):
            st.markdown("#### توزيع أنواع الباقات المتاحة")
            fig3 = go.Figure(go.Bar(
                y=list(p["offer_types"].keys()),
                x=list(p["offer_types"].values()),
                orientation="h",
                marker_color="#171A53",
                text=list(p["offer_types"].values()),
                textposition="auto",
            ))
            fig3.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig3, use_container_width=True)

    # رسم 4: سعر الجيجا مقارنة بباقي السوق
    with r2_c2:
        with st.container(border=True):
            st.markdown("#### متوسط سعر الجيجا مقارنة بباقي السوق (ج.م)")
            comp_names = list(profiles.keys())
            comp_prices = [profiles[c]["avg_price_gb"] for c in comp_names]
            bar_colors = [COMPANY_COLORS[c] if c == selected_company else "#CBD5E1" for c in comp_names]
            fig4 = go.Figure(go.Bar(x=comp_names, y=comp_prices, marker_color=bar_colors, text=[f"{v} ج.م" for v in comp_prices], textposition="auto"))
            fig4.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig4, use_container_width=True)

    # 3. نقاط القوة والتحديات
    s_col, c_col = st.columns(2)
    with s_col:
        st.markdown(
            f"""
            <div class="ts-card" style="border-right:4px solid #10B981;">
                <h4 style="color:#047857; margin-top:0;">✅ أبرز نقاط القوة</h4>
                <ul style="padding-right:18px; color:#334155;">
                    {''.join(f'<li>{s}</li>' for s in p['strengths'])}
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c_col:
        st.markdown(
            f"""
            <div class="ts-card" style="border-right:4px solid #EF4444;">
                <h4 style="color:#B91C1C; margin-top:0;">⚠️ أبرز التحديات والشكاوى</h4>
                <ul style="padding-right:18px; color:#334155;">
                    {''.join(f'<li>{c}</li>' for c in p['challenges'])}
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )