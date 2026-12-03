from services.db_service import get_offers_df, get_provider_profiles

FACTOR_LABELS = {
    "network": "جودة الشبكة والتغطية",
    "price": "السعر الاقتصادي",
    "offers": "تنوع العروض والباقات",
    "service": "خدمة العملاء",
    "app": "تجربة التطبيق",
}

def recommend_offers(max_budget: int, service_type: str, min_gb: int, ranks: dict, user_text: str = ""):
    df = get_offers_df().copy()
    profiles = get_provider_profiles()

    # 1. الفلترة بالقواعد الأساسية (Hard Constraints)
    filtered = df[(df["price"] <= max_budget) & (df["quota_gb"] >= min_gb)]
    if service_type != "الكل":
        filtered = filtered[filtered["type"] == service_type]

    # لو مفيش باقات مطابقة بالظبط، نوسع الفلتر شوية عشان منرجعش شاشة فاضية
    relaxed = False
    if filtered.empty:
        filtered = df.copy()
        if service_type != "الكل":
            filtered = filtered[filtered["type"] == service_type]
        relaxed = True

    # 2. حساب الأوزان من ترتيب المستخدم (1 = وزن 5، 5 = وزن 1)
    weights = {k: 6 - v for k, v in ranks.items()}

    # تعزيز بسيط للأوزان لو المستخدم كتب كلمات مفتاحية في الوصف الحر
    text_lower = (user_text or "").lower()
    if any(w in text_lower for w in ["شبكة", "تغطية", "network", "سريع"]):
        weights["network"] += 2
    if any(w in text_lower for w in ["رخيص", "سعر", "ميزانية", "price", "budget", "توفير"]):
        weights["price"] += 2
    if any(w in text_lower for w in ["خدمة عملاء", "دعم", "service", "support"]):
        weights["service"] += 2
    if any(w in text_lower for w in ["تطبيق", "ابلكيشن", "app"]):
        weights["app"] += 2

    total_weight = sum(weights.values()) or 1
    top_priorities = [k for k, v in ranks.items() if v == min(ranks.values())]

    results = []
    for _, row in filtered.iterrows():
        prof = profiles[row["provider"]]
        scores = prof["scores"]

        # حساب نسبة التطابق المرجّحة
        weighted_score = sum(scores[k] * weights[k] for k in weights) / total_weight

        # مكافأة صغيرة لو السعر أقل من الميزانية بكثير
        budget_bonus = 4 if row["price"] <= max_budget else -10
        match_pct = int(min(98, max(55, round(weighted_score + budget_bonus))))

        # بناء 3 أسباب واضحة للترشيح (Explainability)
        reasons = []
        if not relaxed:
            reasons.append(f"مناسبة لميزانيتك ({row['price']} ج.م) وتوفر {row['quota_gb']} جيجا بسعر {row['price_per_gb']} ج.م/جيجا.")
        else:
            reasons.append(f"أقرب باقة متاحة لاحتياجك بسعر {row['price']} ج.م وسعة {row['quota_gb']} جيجا.")

        for p_key in top_priorities[:2]:
            reasons.append(f"تقييم قوي في أولويتك الأساسية ({FACTOR_LABELS[p_key]}): {scores[p_key]}%.")

        if len(reasons) < 3:
            reasons.append(f"نسبة المشاعر الإيجابية لعملاء {row['provider']} تصل إلى {prof['positive_sentiment']}%.")

        results.append({
            "provider": row["provider"],
            "title": row["title"],
            "type": row["type"],
            "price": row["price"],
            "quota_gb": row["quota_gb"],
            "price_per_gb": row["price_per_gb"],
            "validity": row["validity"],
            "match_pct": match_pct,
            "reasons": reasons[:3],
        })

    results.sort(key=lambda x: x["match_pct"], reverse=True)
    return results[:3], relaxed