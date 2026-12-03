import pandas as pd
import streamlit as st

# ألوان الشركات الثابتة في كل الموقع
COMPANY_COLORS = {
    "Vodafone": "#E60000",
    "Orange": "#FF7900",
    "WE": "#5C2D91",
    "e& Egypt": "#00843D",
}

@st.cache_data
def get_offers_df():
    """داتا الباقات (تُستبدل لاحقاً بـ SQL من جدول FactOffers)"""
    data = [
        # Vodafone
        {"id": 1, "provider": "Vodafone", "title": "فليكس 100", "type": "فليكس / كنترول", "price": 130, "quota_gb": 12, "speed_mbps": None, "validity": 28, "target": "موبايل"},
        {"id": 2, "provider": "Vodafone", "title": "فليكس 200", "type": "فليكس / كنترول", "price": 240, "quota_gb": 28, "speed_mbps": None, "validity": 28, "target": "موبايل"},
        {"id": 3, "provider": "Vodafone", "title": "إكستريم نت 150", "type": "إنترنت موبايل", "price": 180, "quota_gb": 22, "speed_mbps": None, "validity": 30, "target": "موبايل"},
        {"id": 4, "provider": "Vodafone", "title": "Vodafone Home DSL 140GB", "type": "إنترنت منزلي DSL", "price": 210, "quota_gb": 140, "speed_mbps": 30, "validity": 30, "target": "منزلي"},
        {"id": 5, "provider": "Vodafone", "title": "Vodafone Red Essential", "type": "فليكس / كنترول", "price": 450, "quota_gb": 45, "speed_mbps": None, "validity": 30, "target": "موبايل"},
        # Orange
        {"id": 6, "provider": "Orange", "title": "فري ماكس 100", "type": "فليكس / كنترول", "price": 125, "quota_gb": 14, "speed_mbps": None, "validity": 28, "target": "موبايل"},
        {"id": 7, "provider": "Orange", "title": "GO Super 200", "type": "إنترنت موبايل", "price": 220, "quota_gb": 30, "speed_mbps": None, "validity": 30, "target": "موبايل"},
        {"id": 8, "provider": "Orange", "title": "Home DSL 140GB", "type": "إنترنت منزلي DSL", "price": 205, "quota_gb": 140, "speed_mbps": 30, "validity": 30, "target": "منزلي"},
        {"id": 9, "provider": "Orange", "title": "Premier 400", "type": "فليكس / كنترول", "price": 420, "quota_gb": 42, "speed_mbps": None, "validity": 30, "target": "موبايل"},
        # WE
        {"id": 10, "provider": "WE", "title": "WE Space Super 140GB", "type": "إنترنت منزلي DSL", "price": 190, "quota_gb": 140, "speed_mbps": 30, "validity": 30, "target": "منزلي"},
        {"id": 11, "provider": "WE", "title": "WE Space Super 250GB", "type": "إنترنت منزلي DSL", "price": 310, "quota_gb": 250, "speed_mbps": 30, "validity": 30, "target": "منزلي"},
        {"id": 12, "provider": "WE", "title": "Nitro Prime 100", "type": "إنترنت موبايل", "price": 115, "quota_gb": 18, "speed_mbps": None, "validity": 30, "target": "موبايل"},
        {"id": 13, "provider": "WE", "title": "كيكس 150", "type": "فليكس / كنترول", "price": 160, "quota_gb": 20, "speed_mbps": None, "validity": 30, "target": "موبايل"},
        # e& Egypt
        {"id": 14, "provider": "e& Egypt", "title": "حكاية 120", "type": "فليكس / كنترول", "price": 145, "quota_gb": 16, "speed_mbps": None, "validity": 28, "target": "موبايل"},
        {"id": 15, "provider": "e& Egypt", "title": "سوبر كونكت 150", "type": "إنترنت موبايل", "price": 170, "quota_gb": 25, "speed_mbps": None, "validity": 30, "target": "موبايل"},
        {"id": 16, "provider": "e& Egypt", "title": "eHome DSL 140GB", "type": "إنترنت منزلي DSL", "price": 195, "quota_gb": 140, "speed_mbps": 30, "validity": 30, "target": "منزلي"},
        {"id": 17, "provider": "e& Egypt", "title": "إميرالد 350", "type": "فليكس / كنترول", "price": 360, "quota_gb": 40, "speed_mbps": None, "validity": 30, "target": "موبايل"},
    ]
    df = pd.DataFrame(data)
    df["price_per_gb"] = (df["price"] / df["quota_gb"]).round(2)
    return df

@st.cache_data
def get_provider_profiles():
    """ملخص أداء كل شركة (مجمع من الاستبيان وتحليل مشاعر Google Play)"""
    return {
        "Vodafone": {
            "overall_rating": 4.1, "total_offers": 31, "avg_price_gb": 8.4, "positive_sentiment": 68,
            "scores": {"network": 84, "price": 58, "offers": 72, "service": 74, "app": 86},
            "sentiment_split": {"إيجابي": 68, "محايد": 14, "سلبي": 18},
            "offer_types": {"فليكس / كنترول": 14, "إنترنت موبايل": 11, "إنترنت منزلي DSL": 6},
            "strengths": ["أقوى تجربة تطبيق (Ana Vodafone) وسهولة الدفع.", "تغطية شبكة موبايل مستقرة في أغلب المحافظات."],
            "challenges": ["ارتفاع متوسط الأسعار مقارنة بالمنافسين.", "ضغط على خدمة العملاء في أوقات الذروة."]
        },
        "Orange": {
            "overall_rating": 3.9, "total_offers": 30, "avg_price_gb": 7.9, "positive_sentiment": 64,
            "scores": {"network": 76, "price": 66, "offers": 70, "service": 80, "app": 72},
            "sentiment_split": {"إيجابي": 64, "محايد": 16, "سلبي": 20},
            "offer_types": {"فليكس / كنترول": 12, "إنترنت موبايل": 10, "إنترنت منزلي DSL": 8},
            "strengths": ["أعلى تقييم لخدمة العملاء وسرعة حل الشكاوى.", "عروض متوازنة للإنترنت المنزلي والموبايل."],
            "challenges": ["تذبذب جودة الشبكة في بعض المناطق الجديدة.", "تطبيق My Orange يحتاج تحسينات في السرعة."]
        },
        "WE": {
            "overall_rating": 3.8, "total_offers": 175, "avg_price_gb": 5.2, "positive_sentiment": 61,
            "scores": {"network": 65, "price": 88, "offers": 92, "service": 58, "app": 68},
            "sentiment_split": {"إيجابي": 61, "محايد": 15, "سلبي": 24},
            "offer_types": {"إنترنت منزلي DSL": 85, "إنترنت موبايل": 52, "فليكس / كنترول": 38},
            "strengths": ["أكبر تنوع للباقات (175 عرض) وأقل سعر للجيجا.", "الخيار الاقتصادي الأول للإنترنت المنزلي."],
            "challenges": ["تقييمات خدمة العملاء أقل من متوسط السوق.", "بعض الشكاوى من تغطية شبكة الموبايل داخل المباني."]
        },
        "e& Egypt": {
            "overall_rating": 4.0, "total_offers": 70, "avg_price_gb": 6.5, "positive_sentiment": 66,
            "scores": {"network": 74, "price": 79, "offers": 82, "service": 69, "app": 75},
            "sentiment_split": {"إيجابي": 66, "محايد": 14, "سلبي": 20},
            "offer_types": {"فليكس / كنترول": 28, "إنترنت موبايل": 24, "إنترنت منزلي DSL": 18},
            "strengths": ["عروض تنافسية قوية على باقات الداتا والـ Control.", "نمو ملحوظ في الخدمات الرقمية وتطبيق My e&."],
            "challenges": ["تغطية الشبكة متفاوتة خارج المدن الرئيسية.", "شروط بعض العروض الترويجية تحتاج توضيح أكثر."]
        },
    }