import streamlit as st
import plotly.graph_objects as go
from services.db_service import get_provider_profiles, COMPANY_COLORS

def render_compare():
    st.markdown('<div class="hero-badge">المقارنة المباشرة ورؤية السوق (VS Mode)</div>', unsafe_allow_html=True)
    st.markdown('<h1 class="hero-title">مقارنة الشركات والمعيار الدولي</h1>', unsafe_allow_html=True)
    st.markdown('<p class="hero-subtitle">اختار أي شركتين عشان تقارن بينهم وجهًا لوجه في كل المحاور، وشوف وضع السوق المصري مقابل المعايير العالمية.</p>', unsafe_allow_html=True)

    profiles = get_provider_profiles()
    companies = list(profiles.keys())

    # اختيار الشركتين
    with st.container(border=True):
        c1, c_vs, c2 = st.columns([2, 0.5, 2])
        with c1:
            comp_a = st.selectbox("الشركة الأولى", companies, index=0)
        with c_vs:
            st.markdown("<div style='text-align:center; font-size:1.5rem; font-weight:900; color:#171A53; padding-top:26px;'>VS</div>", unsafe_allow_html=True)
        with c2:
            comp_b = st.selectbox("الشركة الثانية", companies, index=2)

    pa, pb = profiles[comp_a], profiles[comp_b]
    ca, cb = COMPANY_COLORS[comp_a], COMPANY_COLORS[comp_b]

    # 1. مقارنة سريعة + Radar Chart
    col_radar, col_metrics = st.columns([1.3, 1], gap="large")

    with col_radar:
        with st.container(border=True):
            st.markdown(f"#### مقارنة شاملة: {comp_a} ضد {comp_b}")
            axes = ["جودة الشبكة", "السعر", "تنوع العروض", "خدمة العملاء", "التطبيق"]
            vals_a = [pa["scores"]["network"], pa["scores"]["price"], pa["scores"]["offers"], pa["scores"]["service"], pa["scores"]["app"]]
            vals_b = [pb["scores"]["network"], pb["scores"]["price"], pb["scores"]["offers"], pb["scores"]["service"], pb["scores"]["app"]]

            fig = go.Figure()
            fig.add_trace(go.Scatterpolar(r=vals_a + [vals_a[0]], theta=axes + [axes[0]], fill="toself", name=comp_a, line_color=ca, opacity=0.65))
            fig.add_trace(go.Scatterpolar(r=vals_b + [vals_b[0]], theta=axes + [axes[0]], fill="toself", name=comp_b, line_color=cb, opacity=0.65))
            fig.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                height=360,
                paper_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=30, r=30, t=20, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
            )
            st.plotly_chart(fig, use_container_width=True)

    with col_metrics:
        st.markdown("#### مقارنة المؤشرات الأساسية")
        metrics = [
            ("التقييم العام", f"{pa['overall_rating']}/5", f"{pb['overall_rating']}/5"),
            ("عدد الباقات المرصودة", f"{pa['total_offers']} باقة", f"{pb['total_offers']} باقة"),
            ("متوسط سعر الجيجا", f"{pa['avg_price_gb']} ج.م", f"{pb['avg_price_gb']} ج.م"),
            ("المشاعر الإيجابية", f"{pa['positive_sentiment']}%", f"{pb['positive_sentiment']}%"),
        ]
        for label, va, vb in metrics:
            st.markdown(
                f"""
                <div class="ts-card" style="padding:12px 16px; margin-bottom:10px;">
                    <div style="text-align:center; font-size:0.82rem; color:#64748B; font-weight:700; margin-bottom:6px;">{label}</div>
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <span style="font-weight:800; color:{ca}; font-size:1.05rem;">{comp_a}: {va}</span>
                        <span style="font-weight:800; color:{cb}; font-size:1.05rem;">{comp_b}: {vb}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # 2. المعيار الدولي (International Benchmark)
    st.markdown("### 🌍 مقارنة السوق المصري بالمعيار الدولي (Benchmark)")
    b1, b2, b3 = st.columns(3)
    benchmarks = [
        ("متوسط الرضا العام", "65% (السوق المصري)", "78% (المعيار الدولي - أوروبا والخليج)"),
        ("تجربة التطبيقات الرقمية", "75% (السوق المصري)", "84% (المعيار الدولي)"),
        ("تنوع الباقات الاقتصادية", "79% (السوق المصري)", "74% (المعيار الدولي)"),
    ]
    for col, (title, eg_val, intl_val) in zip([b1, b2, b3], benchmarks):
        with col:
            st.markdown(
                f"""
                <div class="ts-card" style="padding:16px;">
                    <div style="font-weight:800; color:#171A53; margin-bottom:8px;">{title}</div>
                    <div style="font-size:0.9rem; color:#0EA5E9; font-weight:700;">🇪🇬 {eg_val}</div>
                    <div style="font-size:0.85rem; color:#64748B; margin-top:4px;">🌐 {intl_val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # 3. شريط شفافية البيانات (Data Transparency Footer)
    st.markdown(
        """
        <div style="margin-top:24px; padding:14px 20px; background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px; font-size:0.82rem; color:#64748B; text-align:center;">
            <b>شفافية البيانات (TeleScope.ai):</b> التحليلات مبنية على تقييمات متجر Google Play، و129 استجابة من استبيان المستخدمين، و306 عرض وباقة مجمّعة من المواقع الرسمية للشركات الأربع في نوفمبر 2026. المنصة مستقلة وليست تابعة لأي شركة اتصالات.
        </div>
        """,
        unsafe_allow_html=True,
    )