import streamlit as st
import plotly.graph_objects as go
from services.db_service import COMPANY_COLORS

SAMPLE_REVIEWS = [
    {"provider": "Vodafone", "category": "جودة الشبكة", "sentiment": "إيجابي", "text": "الشبكة ممتازة جدًا في أغلب المناطق والنت سريع ومستقر في المكالمات.", "rating": 5},
    {"provider": "Vodafone", "category": "السعر", "sentiment": "سلبي", "text": "الباقات غليت أوي الفترة الأخيرة ومبتكملش الشهر زي زمان.", "rating": 2},
    {"provider": "Vodafone", "category": "تجربة التطبيق", "sentiment": "إيجابي", "text": "تطبيق Ana Vodafone سهل جدًا وبخلص عليه كل حاجة وفودافون كاش شغال تمام.", "rating": 5},
    {"provider": "Orange", "category": "خدمة العملاء", "sentiment": "إيجابي", "text": "خدمة العملاء محترمة جدًا وحلولي مشكلة الخط الأرضي في نفس اليوم.", "rating": 5},
    {"provider": "Orange", "category": "جودة الشبكة", "sentiment": "سلبي", "text": "الشبكة بتقطع شوية داخل المباني في التجمع، محتاجين تقوية تغطية.", "rating": 2},
    {"provider": "WE", "category": "السعر", "sentiment": "إيجابي", "text": "أحسن أسعار للإنترنت المنزلي وباقات السوبر فيها جيجات كتير مقارنة بباقي الشركات.", "rating": 4},
    {"provider": "WE", "category": "خدمة العملاء", "sentiment": "سلبي", "text": "الانتظار طويل أوي على الخط الساخن لما بيكون فيه عطل.", "rating": 2},
    {"provider": "e& Egypt", "category": "السعر", "sentiment": "إيجابي", "text": "عروض حكاية وسوبر كونكت فيها هدايا وجيجات زيادة كويسة جدًا.", "rating": 4},
    {"provider": "e& Egypt", "category": "تجربة التطبيق", "sentiment": "إيجابي", "text": "تطبيق My e& اتطور جدًا وبقى أسرع وأسهل في تجديد الباقة.", "rating": 4},
]

def render_sentiment():
    st.markdown('<div class="hero-badge">تحليل آراء وتجارب العملاء</div>', unsafe_allow_html=True)
    st.markdown('<h1 class="hero-title">نبض العملاء وتحليل الآراء</h1>', unsafe_allow_html=True)
    st.markdown('<p class="hero-subtitle">استكشف آراء مستخدمي شركات الاتصالات في مصر مصنّفة تلقائيًا حسب المحور (الشبكة، السعر، خدمة العملاء، التطبيق).</p>', unsafe_allow_html=True)

    # 1. الرسم البياني الرئيسي: مقارنة المشاعر الإيجابية عبر الـ 4 فئات
    with st.container(border=True):
        st.markdown("#### مقارنة نسبة المشاعر الإيجابية عبر الـ 4 فئات الأساسية")
        categories = ["جودة الشبكة", "السعر", "خدمة العملاء", "تجربة التطبيق"]
        sentiment_data = {
            "Vodafone": [72, 56, 66, 78],
            "Orange": [65, 62, 74, 67],
            "WE": [54, 78, 51, 64],
            "e& Egypt": [62, 73, 59, 69],
        }

        fig = go.Figure()
        for company, values in sentiment_data.items():
            fig.add_trace(go.Bar(
                name=company,
                x=categories,
                y=values,
                marker_color=COMPANY_COLORS[company],
                text=[f"{v}%" for v in values],
                textposition="auto",
            ))

        fig.update_layout(
            barmode="group",
            height=360,
            yaxis=dict(range=[0, 100], title="نسبة المشاعر الإيجابية (%)"),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
            margin=dict(l=10, r=10, t=30, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)

    # 2. عينات حقيقية من آراء العملاء
    st.markdown("### 💬 عينات من آراء العملاء")
    c1, c2, c3 = st.columns(3)
    with c1:
        f_provider = st.selectbox("اختر الشركة", ["الكل"] + list(COMPANY_COLORS.keys()))
    with c2:
        f_category = st.selectbox("اختر المحور", ["الكل", "جودة الشبكة", "السعر", "خدمة العملاء", "تجربة التطبيق"])
    with c3:
        f_sent = st.selectbox("نوع التقييم", ["الكل", "إيجابي", "سلبي"])

    filtered_reviews = [
        r for r in SAMPLE_REVIEWS
        if (f_provider == "الكل" or r["provider"] == f_provider)
        and (f_category == "الكل" or r["category"] == f_category)
        and (f_sent == "الكل" or r["sentiment"] == f_sent)
    ]

    if not filtered_reviews:
        st.info("مفيش تعليقات مطابقة للفلتر ده حاليًا.")
        return

    for r in filtered_reviews:
        comp_color = COMPANY_COLORS[r["provider"]]
        sent_bg = "#ECFDF5" if r["sentiment"] == "إيجابي" else "#FEF2F2"
        sent_color = "#047857" if r["sentiment"] == "إيجابي" else "#B91C1C"
        stars = "★" * r["rating"] + "☆" * (5 - r["rating"])

        st.markdown(
            f"""
            <div class="ts-card" style="padding:16px; border-right:4px solid {comp_color};">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <div>
                        <span style="background:{comp_color}; color:white; padding:2px 10px; border-radius:999px; font-size:0.78rem; font-weight:700; margin-left:8px;">{r['provider']}</span>
                        <span style="background:#F1F5F9; color:#334155; padding:2px 10px; border-radius:999px; font-size:0.78rem; font-weight:700;">{r['category']}</span>
                    </div>
                    <div>
                        <span style="color:#F59E0B; margin-left:10px; font-size:0.95rem;">{stars}</span>
                        <span style="background:{sent_bg}; color:{sent_color}; padding:3px 10px; border-radius:999px; font-size:0.78rem; font-weight:800;">{r['sentiment']}</span>
                    </div>
                </div>
                <div style="color:#1E293B; font-size:0.95rem; line-height:1.6;">"{r['text']}"</div>
            </div>
            """,
            unsafe_allow_html=True,
        )