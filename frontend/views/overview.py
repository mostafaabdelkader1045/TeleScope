import streamlit as st
import pandas as pd
import plotly.express as px

from services.db_service import (
    get_offers_df,
    get_provider_profiles,
    get_sentiment_summary,
    get_importance_satisfaction,
    get_survey_respondent_profile,
    get_rating_distribution,
    get_negative_review_trend,
    get_developer_response_summary,
    COMPANY_COLORS,
)


PROVIDER_MAPPING = {
    "Vodafone": "Vodafone",
    "Orange": "Orange",
    "WE": "WE",
    "We": "WE",
    "Etisalat": "e& Egypt",
}


def normalize_provider(provider):
    return PROVIDER_MAPPING.get(provider, provider)


def render_overview():

    # Arabic text alignment only. Keep Streamlit layout and sidebar direction unchanged.
    st.markdown("""
    /* Align tabs to the left */
    [data-testid="stTabs"] [role="tablist"] {
    direction: ltr !important;
    justify-content: flex-start !important;
    margin-right: auto !important;
    margin-left: 0 !important;}
    <style>
    /* Align Arabic text without reversing the application layout */
    [data-testid="stMarkdownContainer"] {
        text-align: right;
    }

    [data-testid="stMetricLabel"],
    [data-testid="stMetricValue"],
    [data-testid="stMetricDelta"] {
        text-align: right;
    }

    [data-testid="stAlert"] [data-testid="stMarkdownContainer"] {
        text-align: right;
    }
    </style>
    """, unsafe_allow_html=True)


    # =============================================
    # PAGE HEADER
    # =============================================

    st.markdown(
        '<div class="hero-badge">لوحة ذكاء السوق</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<h1 class="hero-title">نظرة عامة على السوق</h1>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="hero-subtitle">'
        'تحليل شامل لسوق الاتصالات المصري، '
        'يشمل العروض والأسعار ورضا العملاء وتجربتهم.'
        '</p>',
        unsafe_allow_html=True
    )

    # =============================================
    # LOAD DATA
    # =============================================

    offers = get_offers_df()
    profiles = get_provider_profiles()
    sentiment = get_sentiment_summary()

    importance_df = get_importance_satisfaction()
    respondent_df = get_survey_respondent_profile()

    rating_df = get_rating_distribution()
    trend_df = get_negative_review_trend()
    response_df = get_developer_response_summary()

    if offers.empty:
        st.warning("لا تتوفر بيانات للعروض حاليًا.")
        return

    # Normalize providers

    offers["provider"] = offers["provider"].apply(normalize_provider)

    if not sentiment.empty:
        sentiment["provider_name"] = (
            sentiment["provider_name"].apply(normalize_provider)
        )

    # =============================================
    # MAIN TABS
    # =============================================

    tab1, tab2, tab3, tab4 = st.tabs([
        "ملخص السوق",
        "العروض والأسعار",
        "رضا العملاء",
        "تجربة العملاء",
    ])

    # =====================================================
    # TAB 1: MARKET SNAPSHOT
    # =====================================================

    with tab1:

        st.markdown("## مقارنة شركات الاتصالات")

        # ---------------------------------------------
        # Prepare Provider Comparison
        # ---------------------------------------------

        comparison_rows = []

        for provider, profile in profiles.items():

            comparison_rows.append({
                "شركة الاتصالات": provider,
                "إجمالي العروض": profile["total_offers"],
                "متوسط سعر الجيجابايت": profile["avg_price_gb"],
                "التقييم العام": profile["overall_rating"],
            })

        comparison = pd.DataFrame(comparison_rows)

        col1, col2 = st.columns(2)

        # Overall Rating

        with col1:

            with st.container(border=True):

                st.markdown("#### التقييم العام لشركات الاتصالات")

                rating_comparison = comparison.dropna(
                    subset=["التقييم العام"]
                )

                if not rating_comparison.empty:

                    fig = px.bar(
                        rating_comparison,
                        x="شركة الاتصالات",
                        y="التقييم العام",
                        color="شركة الاتصالات",
                        color_discrete_map=COMPANY_COLORS,
                        text_auto=".2f",
                    )

                    fig.update_layout(
                        showlegend=False,
                        height=350,
                        yaxis=dict(range=[0, 5]),
                        xaxis_title="شركة الاتصالات",
                        yaxis_title="التقييم",
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:
                    st.info("لا تتوفر بيانات لتقييم الشركات.")

        # Survey Dimensions Comparison

        with col2:

            with st.container(border=True):

                st.markdown("#### أداء الشركات حسب عوامل الخدمة")

                score_rows = []

                score_labels = {
                    "network": "جودة الشبكة",
                    "price": "الأسعار",
                    "offers": "جودة الإنترنت",
                    "service": "خدمة العملاء",
                    "app": "تطبيق الهاتف المحمول",
                }

                for provider, profile in profiles.items():

                    for key, label in score_labels.items():

                        value = profile["scores"].get(key)

                        if value is not None:

                            score_rows.append({
                                "شركة الاتصالات": provider,
                                "عامل الخدمة": label,
                                "الدرجة": value,
                            })

                if score_rows:

                    scores_df = pd.DataFrame(score_rows)

                    fig = px.bar(
                        scores_df,
                        x="عامل الخدمة",
                        y="الدرجة",
                        color="شركة الاتصالات",
                        barmode="group",
                        color_discrete_map=COMPANY_COLORS,
                    )

                    fig.update_layout(
                        height=350,
                        yaxis=dict(range=[0, 100]),
                        xaxis_title="عامل الخدمة",
                        yaxis_title="الدرجة",
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:
                    st.info("لا تتوفر بيانات لمقارنة عوامل الخدمة.")

        # =============================================
        # BUSINESS INSIGHTS
        # =============================================

        st.markdown("---")
        st.markdown("## رؤى الأعمال")

        st.markdown("### مؤشرات السوق الرئيسية")

        # Offers by Provider

        offers_by_provider = (
            offers.groupby("provider")
            .size()
            .sort_values(ascending=False)
        )

        largest_catalog_provider = offers_by_provider.index[0]
        largest_catalog_count = offers_by_provider.iloc[0]

        # أعلى نسبة تقييمات بخمس نجوم

        five_star = pd.DataFrame()

        if not rating_df.empty:

            five_star = rating_df[
                rating_df["score"].astype(str) == "5"
            ]

        best_rating_provider = None
        best_rating_percentage = None

        if not five_star.empty:

            best_rating = five_star.loc[
                five_star["percentage"].idxmax()
            ]

            best_rating_provider = best_rating["provider_name"]
            best_rating_percentage = best_rating["percentage"]

        # أعلى تقييم في الاستبيان

        valid_profiles = {
            provider: profile
            for provider, profile in profiles.items()
            if profile["overall_rating"] is not None
        }

        best_survey_provider = None

        if valid_profiles:

            best_survey_provider = max(
                valid_profiles.items(),
                key=lambda item: item[1]["overall_rating"]
            )

        # أعلى معدل استجابة من الشركات

        best_response = None

        if not response_df.empty:

            best_response = response_df.loc[
                response_df["response_rate"].idxmax()
            ]

        # أكثر فئات العروض شيوعًا

        most_common_offer = offers["type"].value_counts().idxmax()

        # =============================================
        # INSIGHT CARDS
        # =============================================

        col1, col2, col3, col4 = st.columns(4)

        with col1:

            st.metric(
                "أكبر مجموعة من العروض",
                largest_catalog_provider,
                f"{largest_catalog_count} عروض"
            )

        with col2:

            if best_rating_provider:

                st.metric(
                    "أعلى نسبة تقييمات بخمس نجوم",
                    normalize_provider(best_rating_provider),
                    f"{best_rating_percentage:.2f}%"
                )

            else:
                st.metric("أعلى نسبة تقييمات بخمس نجوم", "N/A")

        with col3:

            if best_survey_provider:

                st.metric(
                    "أعلى تقييم في الاستبيان",
                    best_survey_provider[0],
                    f"{best_survey_provider[1]['overall_rating']:.2f} / 5"
                )

            else:
                st.metric("أعلى تقييم في الاستبيان", "N/A")

        with col4:

            if best_response is not None:

                st.metric(
                    "أعلى معدل استجابة من الشركات",
                    normalize_provider(best_response["provider_name"]),
                    f"{best_response['response_rate']:.2f}%"
                )

            else:
                st.metric("أعلى معدل استجابة من الشركات", "N/A")

        # =============================================
        # KEY FINDINGS
        # =============================================

        st.markdown("### أهم النتائج")

        insight_col1, insight_col2 = st.columns(2)

        with insight_col1:

            with st.container(border=True):

                st.markdown("#### فرص تحسين تجربة العملاء")

                if not importance_df.empty:

                    lowest_factor = importance_df.loc[
                        importance_df["satisfaction_score"].idxmin()
                    ]

                    gap = (
                        lowest_factor["importance_score"]
                        - lowest_factor["satisfaction_score"]
                    )

                    st.markdown(
                        f"""
                        - **أقل مستوى رضا:** {lowest_factor['factor']}
                          ({lowest_factor['satisfaction_score']:.2f} / 5).

                        - **أهمية العامل للعملاء:** 
                          {lowest_factor['importance_score']:.2f} / 5.

                        - **فجوة الرضا:** {gap:.2f} points.
                        """
                    )

                else:
                    st.info("لا تتوفر بيانات عن رضا العملاء.")

        with insight_col2:

            with st.container(border=True):

                st.markdown("#### مشهد عروض السوق")

                st.markdown(
                    f"""
                    - **أكثر فئات العروض شيوعًا:** {most_common_offer}.

                    - **أكبر مجموعة من العروض:** {largest_catalog_provider}.

                    - **إجمالي العروض:** {len(offers):,}.
                    """
                )

        st.caption(
            "تعكس هذه الرؤى مراجعات Google Play التي جُمعت، "
            "وعروض شركات الاتصالات وإجابات الاستبيان. عدد العروض لا يعبر "
            "عن الحصة السوقية الفعلية."
        )

    # =====================================================
    # TAB 2: OFFERS & PRICING
    # =====================================================

    with tab2:

        st.markdown("## تحليل عروض السوق")

        # ---------------------------------------------
        # Offers Distribution
        # ---------------------------------------------

        col1, col2 = st.columns(2)

        with col1:

            with st.container(border=True):

                st.markdown("#### توزيع العروض حسب الشركة والنوع")

                offers_by_type = (
                    offers.groupby(["provider", "type"])
                    .size()
                    .reset_index(name="عدد العروض")
                )

                fig = px.bar(
                    offers_by_type,
                    x="provider",
                    y="عدد العروض",
                    color="type",
                    barmode="stack",
                    color_discrete_sequence=px.colors.qualitative.Set2,
                )

                fig.update_layout(
                    height=400,
                    xaxis_title="شركة الاتصالات",
                    yaxis_title="عدد العروض",
                    legend_title="نوع العرض",
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        with col2:

            with st.container(border=True):

                st.markdown("#### توزيع خدمات السوق")

                offer_types = (
                    offers.groupby("type")
                    .size()
                    .reset_index(name="عدد العروض")
                    .sort_values("عدد العروض", ascending=False)
                )

                fig = px.pie(
                    offer_types,
                    names="type",
                    values="عدد العروض",
                    hole=0.5,
                )

                fig.update_layout(height=400)

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        # ---------------------------------------------
        # تحليل الأسعار
        # ---------------------------------------------

        st.markdown("---")
        st.markdown("## تحليل الأسعار")

        col1, col2 = st.columns(2)

        with col1:

            with st.container(border=True):

                st.markdown("#### متوسط سعر الجيجابايت")

                data_per_gb = offers[
                    (offers["validity"] >= 28)
                    & (offers["quota_gb"] > 0)
                    & (offers["price_per_gb"] > 0)
                ].copy()

                if not data_per_gb.empty:

                    price_data = (
                        data_per_gb.groupby("provider")["price_per_gb"]
                        .mean()
                        .reset_index()
                    )

                    fig = px.bar(
                        price_data,
                        x="provider",
                        y="price_per_gb",
                        color="provider",
                        color_discrete_map=COMPANY_COLORS,
                        text_auto=".2f",
                    )

                    fig.update_layout(
                        showlegend=False,
                        height=350,
                        xaxis_title="شركة الاتصالات",
                        yaxis_title="متوسط سعر الجيجابايت (EGP)",
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:
                    st.info("البيانات غير كافية لمقارنة سعر الجيجابايت.")

        with col2:

            with st.container(border=True):

                st.markdown("#### توزيع أسعار العروض حسب نوع الخدمة")

                price_data = offers.dropna(
                    subset=["price"]
                ).copy()

                if not price_data.empty:

                    fig = px.box(
                        price_data,
                        x="type",
                        y="price",
                        points="outliers",
                    )

                    fig.update_layout(
                        height=350,
                        xaxis_title="نوع الخدمة",
                        yaxis_title="السعر (جنيه)",
                        xaxis_tickangle=-35,
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:
                    st.info("لا تتوفر بيانات للأسعار.")

    # =====================================================
    # TAB 3: CUSTOMER SATISFACTION
    # =====================================================

    with tab3:

        st.markdown("## تحليل رضا العملاء")

        if not importance_df.empty:

            # -----------------------------------------
            # Calculate Insights
            # -----------------------------------------

            lowest_satisfaction = importance_df.loc[
                importance_df["satisfaction_score"].idxmin()
            ]

            importance_df["gap"] = (
                importance_df["importance_score"]
                - importance_df["satisfaction_score"]
            )

            largest_gap = importance_df.loc[
                importance_df["gap"].idxmax()
            ]

            total_respondents = (
                respondent_df["respondent_count"].sum()
                if not respondent_df.empty
                else 0
            )

            # -----------------------------------------
            # KPI Cards
            # -----------------------------------------

            st.markdown("### مؤشرات رضا العملاء")

            kpi1, kpi2, kpi3 = st.columns(3)

            with kpi1:

                st.metric(
                    "إجمالي المشاركين",
                    f"{total_respondents:,}"
                )

            with kpi2:

                st.metric(
                    "أقل مستوى رضا",
                    f"{lowest_satisfaction['satisfaction_score']:.2f} / 5",
                    lowest_satisfaction["factor"]
                )

            with kpi3:

                st.metric(
                    "Largest Importance-فجوة الرضا",
                    f"{largest_gap['gap']:.2f}",
                    largest_gap["factor"]
                )

            # -----------------------------------------
            # Importance vs Satisfaction
            # -----------------------------------------

            col1, col2 = st.columns(2)

            with col1:

                with st.container(border=True):

                    st.markdown("#### الأهمية مقابل مستوى الرضا")

                    comparison_df = importance_df.melt(
                        id_vars=["factor"],
                        value_vars=[
                            "importance_score",
                            "satisfaction_score"
                        ],
                        var_name="metric",
                        value_name="score"
                    )

                    comparison_df["metric"] = comparison_df[
                        "metric"
                    ].map({
                        "importance_score": "الأهمية",
                        "satisfaction_score": "الرضا"
                    })

                    fig = px.bar(
                        comparison_df,
                        x="factor",
                        y="score",
                        color="metric",
                        barmode="group",
                        text_auto=".2f",
                        color_discrete_map={
                            "الأهمية": "#2563EB",
                            "الرضا": "#10B981"
                        }
                    )

                    fig.update_layout(
                        height=400,
                        xaxis_title="عامل الخدمة",
                        yaxis_title="الدرجة",
                        yaxis=dict(range=[0, 5]),
                        legend_title="المقياس"
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

            with col2:

                with st.container(border=True):

                    st.markdown("#### توزيع الإنفاق الشهري للعملاء")

                    if not respondent_df.empty:

                        spending_df = (
                            respondent_df.groupby("spending_category")[
                                "respondent_count"
                            ]
                            .sum()
                            .reset_index()
                            .sort_values(
                                "respondent_count",
                                ascending=False
                            )
                        )

                        fig = px.pie(
                            spending_df,
                            names="spending_category",
                            values="respondent_count",
                            hole=0.5,
                        )

                        fig.update_layout(
                            height=400,
                            legend_title="الإنفاق الشهري",
                        )

                        st.plotly_chart(
                            fig,
                            use_container_width=True
                        )

                    else:
                        st.info("لا تتوفر بيانات عن خصائص المشاركين.")

            # -----------------------------------------
            # Tenure Distribution
            # -----------------------------------------

            with st.container(border=True):

                st.markdown("#### توزيع مدة اشتراك العملاء")

                if not respondent_df.empty:

                    tenure_df = (
                        respondent_df.groupby("tenure_category")[
                            "respondent_count"
                        ]
                        .sum()
                        .reset_index()
                    )

                    fig = px.bar(
                        tenure_df,
                        x="tenure_category",
                        y="respondent_count",
                        text="respondent_count",
                    )

                    fig.update_layout(
                        height=320,
                        xaxis_title="مدة الاشتراك",
                        yaxis_title="عدد المشاركين",
                        showlegend=False,
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:
                    st.info("لا تتوفر بيانات عن مدة الاشتراك.")

        else:
            st.info("لا تتوفر بيانات رضا العملاء حاليًا.")

    # =====================================================
    # TAB 4: CUSTOMER EXPERIENCE
    # =====================================================

    with tab4:

        st.markdown("## تحليل تجربة العملاء")

        # ---------------------------------------------
        # Rating & Sentiment Distribution
        # ---------------------------------------------

        col1, col2 = st.columns(2)

        # Google Play Ratings

        with col1:

            with st.container(border=True):

                st.markdown("#### توزيع تقييمات Google Play")

                if not rating_df.empty:

                    rating_display = rating_df.copy()
                    rating_display["score"] = (
                        rating_display["score"].astype(str)
                    )

                    fig = px.bar(
                        rating_display,
                        x="provider_name",
                        y="percentage",
                        color="score",
                        barmode="stack",
                        text_auto=".1f",
                        color_discrete_sequence=px.colors.sequential.Blues,
                    )

                    fig.update_layout(
                        height=400,
                        xaxis_title="شركة الاتصالات",
                        yaxis_title="النسبة المئوية",
                        yaxis=dict(range=[0, 100]),
                        legend_title="تقييم النجوم",
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:
                    st.info("لا تتوفر بيانات لتوزيع التقييمات.")

        # Sentiment Distribution

        with col2:

            with st.container(border=True):

                st.markdown("#### توزيع مشاعر العملاء")

                if not sentiment.empty:

                    sentiment_labels = {
                        "positive": "إيجابي",
                        "neutral": "محايد",
                        "negative": "سلبي",
                    }

                    sentiment_display = sentiment.copy()

                    sentiment_display["sentiment_label"] = (
                        sentiment_display["sentiment"].map(
                            sentiment_labels
                        )
                    )

                    fig = px.bar(
                        sentiment_display,
                        x="provider_name",
                        y="percentage",
                        color="sentiment_label",
                        barmode="stack",
                        text_auto=".1f",
                        color_discrete_map={
                            "إيجابي": "#10B981",
                            "محايد": "#94A3B8",
                            "سلبي": "#EF4444",
                        },
                    )

                    fig.update_layout(
                        height=400,
                        xaxis_title="شركة الاتصالات",
                        yaxis_title="النسبة المئوية",
                        yaxis=dict(range=[0, 100]),
                        legend_title="المشاعر",
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                else:
                    st.info("لا تتوفر بيانات لتحليل المشاعر.")

        # ---------------------------------------------
        # Negative Review Trend
        # ---------------------------------------------

        st.markdown("---")

        with st.container(border=True):

            st.markdown("#### الاتجاه السنوي للمراجعات السلبية")

            if not trend_df.empty:

                trend_display = trend_df[
                    trend_df["review_year"] >= 2021
                ].copy()

                if not trend_display.empty:

                    fig = px.line(
                        trend_display,
                        x="review_year",
                        y="negative_percentage",
                        color="provider_name",
                        markers=True,
                        color_discrete_map=COMPANY_COLORS,
                    )

                    fig.update_layout(
                        height=400,
                        xaxis_title="السنة",
                        yaxis_title="المراجعات السلبية (%)",
                        legend_title="شركة الاتصالات",
                    )

                    st.plotly_chart(
                        fig,
                        use_container_width=True
                    )

                    st.caption(
                        "المراجعات السلبية تمثل التقييمات بنجمة أو نجمتين. "
                        "بيانات عام 2026 غير مكتملة وتعتمد على أحدث "
                        "السجلات المتاحة في قاعدة البيانات."
                    )

                else:
                    st.info("لا تتوفر بيانات للاتجاه الزمني للمراجعات السلبية خلال هذه الفترة.")

            else:
                st.info("لا تتوفر بيانات للاتجاه الزمني للمراجعات السلبية.")

        # ---------------------------------------------
        # معدل استجابة الشركات للمراجعات
        # ---------------------------------------------

        with st.container(border=True):

            st.markdown("#### معدل استجابة الشركات للمراجعات")

            if not response_df.empty:

                response_display = response_df.copy()

                response_display["provider_name"] = (
                    response_display["provider_name"].apply(
                        normalize_provider
                    )
                )

                fig = px.bar(
                    response_display,
                    x="provider_name",
                    y="response_rate",
                    color="provider_name",
                    color_discrete_map=COMPANY_COLORS,
                    text_auto=".1f",
                )

                fig.update_layout(
                    height=350,
                    showlegend=False,
                    xaxis_title="شركة الاتصالات",
                    yaxis_title="معدل الاستجابة (%)",
                    yaxis=dict(range=[0, 100]),
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

                st.caption(
                    "يُحسب معدل الاستجابة بناءً على المراجعات التي سُجلت لها "
                    "ردود من الشركات المطورة. عدم وجود ردود مسجلة لشركة WE "
                    "لا يعني بالضرورة أن الشركة لا ترد مطلقًا."
                )

            else:
                st.info("لا تتوفر بيانات عن استجابة الشركات.")