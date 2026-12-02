"""Retirement Monte Carlo in plain Python (no LLM).

The simulation is tuned for Egypt and uses the user's own answers
(age, retirement age, monthly savings, monthly income goal).

Everything is in *today's* Egyptian pounds: the returns below are "real" returns
(after inflation). Egyptian inflation is high and changes a lot, so working after
inflation avoids guessing a future inflation rate. These are rough
assumptions, not forecasts.
"""

import json
import random
import zlib

from app.services.portfolio import exposure, total_value

RETURNS = {  # real (after-inflation) return per year: (mean, std dev)
    "equity": (0.05, 0.30),        # EGX stocks: bigger swings than US markets
    "fixed_income": (0.02, 0.05),  # T-bills / bonds after inflation
    "real_estate": (0.04, 0.15),
    "commodities": (0.03, 0.18),   # gold
    "cash": (0.00, 0.03),          # bank deposits roughly keep up with inflation, at best
}
PLAN_TO_AGE = 85    # money should last until this age
RUNS = 500


def allocation_weights(portfolio: dict) -> dict[str, float]:
    value = total_value(portfolio) or 1
    split = exposure(portfolio, "allocation_asset_class", include_cash=True)
    weights = {k: split.get(k, 0) / value for k in RETURNS}
    weights["equity"] += max(0.0, 1 - sum(weights.values()))  # untagged value counted as equity
    return weights


def _year_return(weights: dict[str, float], rng) -> float:
    return sum(w * rng.gauss(*RETURNS[k]) for k, w in weights.items())


def seed_for(*inputs) -> int:
    """The same inputs always give the same seed, so the same plan always gets the same result.

    Without this, two analyses of an unchanged portfolio showed different success rates
    (5.4% then 7.8%), which looks like something changed when nothing did.
    """
    return zlib.crc32(json.dumps(inputs, sort_keys=True, default=str).encode())


def _percentile(sorted_values: list[float], p: float) -> float:
    return sorted_values[min(len(sorted_values) - 1, int(p * len(sorted_values)))]


def monte_carlo(start: float, age: int, retire_age: int, yearly_saving: float,
                yearly_income: float, weights: dict, seed: int | None = None) -> dict:
    """Simulate RUNS possible futures. Saves until retire_age, then spends until PLAN_TO_AGE.

    With a seed the result is repeatable; without one it uses the global `random` state.
    """
    rng = random.Random(seed) if seed is not None else random  # the module has .gauss too
    work_years, retired_years = retire_age - age, PLAN_TO_AGE - retire_age
    paths = []  # one list of yearly values per run
    successes = 0
    for _ in range(RUNS):
        value, path, ok = start, [start], True
        for year in range(work_years + retired_years):
            if year < work_years:
                value = value * (1 + _year_return(weights, rng)) + yearly_saving
            else:
                value = value * (1 + _year_return(weights, rng)) - yearly_income
                if value <= 0:
                    value, ok = 0.0, False
            path.append(max(0.0, value))
        paths.append(path)
        successes += ok

    # Bad (10th), middle (50th) and good (90th percentile) outcome for every year
    bands = []
    for year in range(work_years + retired_years + 1):
        column = sorted(p[year] for p in paths)
        bands.append({
            "age": age + year,
            "p10": round(_percentile(column, 0.10)),
            "p50": round(_percentile(column, 0.50)),
            "p90": round(_percentile(column, 0.90)),
        })
    at_retirement = bands[work_years]
    return {
        "success_rate": round(successes / RUNS * 100, 1),
        "value_at_retirement_p10": at_retirement["p10"],
        "value_at_retirement_p50": at_retirement["p50"],
        "value_at_retirement_p90": at_retirement["p90"],
        "bands": bands,
    }


def explain(sim: dict, retire_age: int, monthly_income: float) -> dict:
    rate, mid = sim["success_rate"], sim["value_at_retirement_p50"]
    low, high = sim["value_at_retirement_p10"], sim["value_at_retirement_p90"]
    if rate >= 85:
        verdict_en, verdict_ar = "You are on track.", "أنت على المسار الصحيح."
    elif rate >= 70:
        verdict_en, verdict_ar = "You are close, but there is some risk.", "أنت قريب من هدفك، لكن هناك بعض المخاطرة."
    else:
        verdict_en, verdict_ar = "Your plan needs changes to be safe.", "خطتك تحتاج إلى تعديل لتكون آمنة."
    return {
        "en": (f"We tested 500 possible futures for the market. In {rate}% of them, your money lasts until age "
               f"{PLAN_TO_AGE} while you take EGP {monthly_income:,.0f} a month from age {retire_age}. {verdict_en} "
               f"The shaded band shows the range: in a bad case you have about EGP {low:,.0f} at retirement, "
               f"in a middle case EGP {mid:,.0f}, and in a good case EGP {high:,.0f}. "
               f"All amounts are in today's money."),
        "ar": (f"اختبرنا 500 مستقبل محتمل للسوق. في {rate}% منها تكفي أموالك حتى سن {PLAN_TO_AGE} "
               f"مع سحب {monthly_income:,.0f} جنيه شهريًا بداية من سن {retire_age}. {verdict_ar} "
               f"المنطقة الملونة توضح النطاق: في الحالة السيئة يكون لديك حوالي {low:,.0f} جنيه عند التقاعد، "
               f"وفي الحالة المتوسطة {mid:,.0f} جنيه، وفي الحالة الجيدة {high:,.0f} جنيه. "
               f"كل المبالغ بقيمة الجنيه اليوم."),
    }
