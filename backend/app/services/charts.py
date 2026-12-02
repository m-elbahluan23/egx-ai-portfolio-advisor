"""Charts: chart data in plain Python (no LLM needed).

Each chart has:
  kind     - how the website draws it (pie, bar, concentration, history, compare)
  data     - points that use keys (e.g. "technology", "COMI"); the website translates the keys
  explain  - a short, plain explanation with the user's own numbers, in English and Arabic
"""

from app.services.portfolio import exposure, position_value, total_value

CONCENTRATION_LIMIT = 20  # % - above this, one stock is a big risk

AR_LABELS = {
    "equity": "الأسهم", "fixed_income": "السندات وأذون الخزانة", "real_estate": "العقارات",
    "commodities": "السلع والذهب", "cash": "النقد", "alternatives": "استثمارات بديلة",
    "technology": "التكنولوجيا", "healthcare": "الرعاية الصحية", "financials": "البنوك والخدمات المالية",
    "consumer_discretionary": "السلع الاستهلاكية غير الأساسية", "consumer_staples": "السلع الاستهلاكية الأساسية",
    "industrials": "الصناعة", "energy": "الطاقة", "materials": "المواد الأساسية", "utilities": "المرافق",
    "communication": "الاتصالات", "treasury": "أذون الخزانة", "corporate": "سندات الشركات",
    "mortgage": "التمويل العقاري", "government_related": "سندات حكومية", "diversified": "متنوع", "other": "أخرى",
}


def en_label(key: str) -> str:
    return key.replace("_", " ")


def ar_label(key: str) -> str:
    return AR_LABELS.get(key, key)


def _pct(part: float, whole: float) -> float:
    return round(part / whole * 100, 1) if whole else 0.0


def _ar_num(value: float) -> str:
    return f"{value:,.0f}"


def asset_allocation(portfolio: dict) -> dict:
    value = total_value(portfolio)
    split = exposure(portfolio, "allocation_asset_class", include_cash=True)
    data = [{"key": k, "value": round(v, 2), "percent": _pct(v, value)}
            for k, v in sorted(split.items(), key=lambda kv: -kv[1]) if v > 0]
    top = data[0] if data else {"key": "equity", "percent": 0}
    return {
        "kind": "pie",
        "data": data,
        "explain": {
            "en": f"This shows what kind of assets your money is in. The biggest part is {en_label(top['key'])} "
                  f"at {top['percent']}% of everything you own.",
            "ar": f"يوضح هذا الرسم نوع الأصول التي تضع فيها أموالك. أكبر جزء هو ({ar_label(top['key'])}) "
                  f"بنسبة {top['percent']}% من إجمالي ما تملكه.",
        },
    }


def sectors(portfolio: dict) -> dict:
    split = exposure(portfolio, "allocation_sectors")
    invested = sum(split.values())
    data = [{"key": k, "value": round(v, 2), "percent": _pct(v, invested)}
            for k, v in sorted(split.items(), key=lambda kv: -kv[1]) if v > 0]
    top = data[0] if data else {"key": "-", "percent": 0}
    count = len(data)
    return {
        "kind": "bar",
        "data": data,
        "explain": {
            "en": f"Your stocks are spread over {count} industries. The largest is {en_label(top['key'])} "
                  f"with {top['percent']}% of your invested money. If one industry has a bad year, "
                  f"a bigger share there means a bigger hit to you.",
            "ar": f"أسهمك موزعة على {count} قطاعات. أكبرها قطاع ({ar_label(top['key'])}) بنسبة {top['percent']}% "
                  f"من المبلغ المستثمر. إذا مر قطاع بسنة سيئة، فكلما زادت حصتك فيه زادت خسارتك.",
        },
    }


def concentration(portfolio: dict) -> dict:
    """Each holding's share of the invested money, with a warning line at 20%."""
    by_symbol: dict[str, float] = {}
    names: dict[str, str] = {}
    for account in portfolio["accounts"]:
        for p in account["positions"]:
            by_symbol[p["symbol"]] = by_symbol.get(p["symbol"], 0) + position_value(p)
            names[p["symbol"]] = p["name"]
    invested = sum(by_symbol.values())
    data = [{"key": s, "name": names[s], "value": round(v, 2), "percent": _pct(v, invested)}
            for s, v in sorted(by_symbol.items(), key=lambda kv: -kv[1])[:10]]
    over = [d["key"] for d in data if d["percent"] > CONCENTRATION_LIMIT]
    if over:
        en_tail = f"{', '.join(over)} {'is' if len(over) == 1 else 'are'} above the {CONCENTRATION_LIMIT}% line, so a fall there would hurt your whole portfolio."
        ar_tail = f"السهم ({'، '.join(over)}) فوق خط {CONCENTRATION_LIMIT}%، لذلك أي هبوط فيه سيؤثر على محفظتك كلها."
    else:
        en_tail = f"No single stock is above the {CONCENTRATION_LIMIT}% line, which is a healthy spread."
        ar_tail = f"لا يوجد سهم واحد فوق خط {CONCENTRATION_LIMIT}%، وهذا توزيع صحي."
    return {
        "kind": "concentration",
        "limit": CONCENTRATION_LIMIT,
        "data": data,
        "explain": {
            "en": f"Each bar is one stock's share of your invested money. {en_tail}",
            "ar": f"كل عمود يمثل حصة سهم واحد من أموالك المستثمرة. {ar_tail}",
        },
    }


def value_history(portfolio: dict, history: dict[str, list[tuple[str, float]]]) -> dict:
    """What today's holdings would have been worth at each month-end over the last year."""
    cash = sum(float(a.get("cash_balance") or 0) for a in portfolio["accounts"])
    quantities: dict[str, float] = {}
    for account in portfolio["accounts"]:
        for p in account["positions"]:
            quantities[p["symbol"]] = quantities.get(p["symbol"], 0) + float(p["quantity"])
    months = sorted({m for series in history.values() for m, _ in series})
    data = []
    for month in months:
        stocks = 0.0
        for symbol, qty in quantities.items():
            prices = dict(history.get(symbol, []))
            if month in prices:
                stocks += qty * prices[month]
        data.append({"date": month, "value": round(stocks + cash, 2)})
    if len(data) >= 2 and data[0]["value"]:
        first, last = data[0]["value"], data[-1]["value"]
        change = _pct(last - first, first)
        direction_en = "grown" if change >= 0 else "fallen"
        direction_ar = "زادت" if change >= 0 else "انخفضت"
        en = (f"If you had held today's shares for the whole year, your portfolio would have {direction_en} "
              f"by {abs(change)}%, from EGP {first:,.0f} to EGP {last:,.0f}. "
              f"Prices on the EGX can move a lot from month to month, so judge the trend, not one month.")
        ar = (f"لو كنت تملك نفس أسهمك الحالية طوال العام، لكانت قيمة محفظتك قد {direction_ar} "
              f"بنسبة {abs(change)}%، من {_ar_num(first)} جنيه إلى {_ar_num(last)} جنيه. "
              f"أسعار البورصة المصرية تتحرك كثيرًا من شهر لآخر، لذلك انظر إلى الاتجاه العام وليس إلى شهر واحد.")
    else:
        en, ar = "Not enough price history yet.", "لا يوجد تاريخ أسعار كافٍ حتى الآن."
    return {"kind": "history", "data": data, "explain": {"en": en, "ar": ar}}


def actual_vs_target(portfolio: dict) -> dict:
    """Stocks vs safer assets: what you have now compared with the target from your risk level."""
    targets = portfolio["user"].get("asset_class_targets") or {"equity": 60, "safe": 40}
    value = total_value(portfolio)
    split = exposure(portfolio, "allocation_asset_class", include_cash=True)
    stocks = _pct(split.get("equity", 0) + split.get("real_estate", 0), value)
    safe = round(100 - stocks, 1)
    data = [
        {"key": "stocks", "actual": stocks, "target": targets.get("equity", 60)},
        {"key": "safe", "actual": safe, "target": targets.get("safe", 40)},
    ]
    gap = round(stocks - targets.get("equity", 60), 1)
    if abs(gap) <= 5:
        en = f"Your split is close to your target ({stocks}% stocks vs {targets.get('equity')}% target). Good."
        ar = f"توزيعك قريب من هدفك ({stocks}% أسهم مقابل هدف {targets.get('equity')}%). هذا جيد."
    elif gap > 0:
        en = (f"You have {stocks}% in stocks, {gap} points more than your target of {targets.get('equity')}%. "
              f"That is more risk than you chose; moving some money to safer assets would bring you closer.")
        ar = (f"لديك {stocks}% في الأسهم، أي أكثر من هدفك ({targets.get('equity')}%) بـ {gap} نقطة. "
              f"هذه مخاطرة أعلى مما اخترت، ونقل جزء من المال إلى أصول أكثر أمانًا يقربك من هدفك.")
    else:
        en = (f"You have {stocks}% in stocks, {abs(gap)} points less than your target of {targets.get('equity')}%. "
              f"You are taking less risk than you chose, which may mean slower growth.")
        ar = (f"لديك {stocks}% في الأسهم، أي أقل من هدفك ({targets.get('equity')}%) بـ {abs(gap)} نقطة. "
              f"أنت تأخذ مخاطرة أقل مما اخترت، وقد يعني ذلك نموًا أبطأ.")
    return {"kind": "compare", "data": data, "explain": {"en": en, "ar": ar}}


def build_charts(portfolio: dict, history: dict | None = None) -> dict:
    return {
        "actual_vs_target": actual_vs_target(portfolio),
        "value_history": value_history(portfolio, history or {}),
        "asset_allocation": asset_allocation(portfolio),
        "sectors": sectors(portfolio),
        "concentration": concentration(portfolio),
    }
