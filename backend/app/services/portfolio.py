"""Plain-Python portfolio maths shared by the agents."""


def position_value(position: dict) -> float:
    return float(position.get("quantity") or 0) * float(position.get("current_price") or 0)


def total_value(portfolio: dict) -> float:
    total = 0.0
    for account in portfolio["accounts"]:
        total += float(account.get("cash_balance") or 0)
        total += sum(position_value(p) for p in account["positions"])
    return total


def exposure(portfolio: dict, field: str, include_cash: bool = False) -> dict[str, float]:
    """Dollar value split by one allocation field (regions, sectors or asset class)."""
    totals: dict[str, float] = {}
    for account in portfolio["accounts"]:
        if include_cash:
            cash = float(account.get("cash_balance") or 0)
            if cash:
                totals["cash"] = totals.get("cash", 0) + cash
        for p in account["positions"]:
            value = position_value(p)
            for name, pct in (p.get(field) or {}).items():
                totals[name] = totals.get(name, 0) + value * float(pct) / 100
    return totals


def top_holdings(portfolio: dict, n: int = 10) -> list[tuple[str, float]]:
    by_symbol: dict[str, float] = {}
    for account in portfolio["accounts"]:
        for p in account["positions"]:
            by_symbol[p["symbol"]] = by_symbol.get(p["symbol"], 0) + position_value(p)
    return sorted(by_symbol.items(), key=lambda kv: kv[1], reverse=True)[:n]


def profile_text(user: dict) -> str:
    """The investor's start-up answers in one line (goes into the system prompt as runtime context)."""
    targets = user.get("asset_class_targets") or {}
    return (
        f"Investor: age {user.get('age')}, wants to retire at {user.get('retirement_age')}, "
        f"saves EGP {float(user.get('monthly_savings') or 0):,.0f}/month, "
        f"wants EGP {float(user.get('monthly_income_goal') or 0):,.0f}/month in retirement (today's money), "
        f"risk level {user.get('risk_level')} (target {targets.get('equity')}% stocks / {targets.get('safe')}% safer assets)"
    )


def stock_weights(portfolio: dict) -> dict[str, float]:
    """Each stock's share of the invested money (not cash), in percent."""
    holdings = top_holdings(portfolio, 1000)
    invested = sum(v for _, v in holdings)
    return {s: round(v / invested * 100, 1) for s, v in holdings} if invested else {}


def stocks_share(portfolio: dict) -> float:
    """Percent of everything (cash included) in stocks and real estate shares."""
    value = total_value(portfolio)
    split = exposure(portfolio, "allocation_asset_class", include_cash=True)
    return round((split.get("equity", 0) + split.get("real_estate", 0)) / value * 100, 1) if value else 0.0


def cash_total(portfolio: dict) -> float:
    return sum(float(a.get("cash_balance") or 0) for a in portfolio["accounts"])


def target_gap(portfolio: dict) -> dict:
    """Stocks share of everything vs the target from the risk level, and which way to move."""
    targets = (portfolio.get("user") or {}).get("asset_class_targets") or {"equity": 60, "safe": 40}
    actual, target = stocks_share(portfolio), float(targets.get("equity", 60))
    gap = round(actual - target, 1)
    if abs(gap) <= 5:
        direction = "close to the target: keep the split, no big shift needed"
    elif gap < 0:
        direction = "BELOW the target: move some cash into EGX stocks (do not move more money into safer assets)"
    else:
        direction = "ABOVE the target: move some money from stocks into safer assets (cash, deposits, T-bills)"
    return {"actual": actual, "target": target, "gap": gap, "direction": direction}


def _shares(parts: dict[str, float], base: float) -> str:
    return ", ".join(f"{k} {v / base * 100:.1f}%" for k, v in sorted(parts.items(), key=lambda kv: -kv[1]))


def summary_text(portfolio: dict) -> str:
    """A compact text version of the portfolio for LLM prompts (the profile is sent separately).

    Every percentage says what it is a share of, because "share of invested money" and
    "share of everything" are easy to mix up. The model is told to copy these numbers.
    """
    value = total_value(portfolio)
    lines = [f"Total portfolio value: EGP {value:,.2f}"]
    for account in portfolio["accounts"]:
        lines.append(f"\nAccount: {account['account_name']} (cash EGP {float(account['cash_balance'] or 0):,.2f})")
        for p in account["positions"]:
            lines.append(
                f"- {p['symbol']} ({p['name']}): {float(p['quantity']):g} shares, EGP {position_value(p):,.2f}"
            )
    if not value:
        return "\n".join(lines)
    invested = sum(v for _, v in top_holdings(portfolio, 1000))
    cash = cash_total(portfolio)
    gap = target_gap(portfolio)
    lines += [
        "\nKEY NUMBERS (already calculated; copy them, do not calculate other percentages):",
        f"- In stocks: EGP {invested:,.0f}; in cash: EGP {cash:,.0f}",
        f"- Stocks: {gap['actual']}% of everything; target from the risk level: {gap['target']:g}%; "
        f"gap: {gap['gap']:+} points -> {gap['direction']}",
    ]
    if invested:
        weights = stock_weights(portfolio)
        lines.append("- Each stock's share of the money in stocks: " + ", ".join(f"{s} {w}%" for s, w in weights.items()))
        lines.append("- Sectors, share of the money in stocks: " + _shares(exposure(portfolio, "allocation_sectors"), invested))
        lines.append("- Regions, share of the money in stocks: " + _shares(exposure(portfolio, "allocation_regions"), invested))
    lines.append("- Asset classes, share of everything: "
                 + _shares(exposure(portfolio, "allocation_asset_class", include_cash=True), value))
    return "\n".join(lines)


def changes_text(portfolio: dict, previous: dict | None) -> str:
    """What changed since the last analysis, calculated here so the model does not have to."""
    if not previous:
        return ""
    before, now = float(previous.get("total_value") or 0), total_value(portfolio)
    change = f"{(now - before) / before * 100:+.1f}%" if before else "n/a"
    old_w, new_w = previous.get("weights") or {}, stock_weights(portfolio)
    rows = []
    for symbol in sorted(set(old_w) | set(new_w), key=lambda s: -new_w.get(s, 0)):
        a, b = old_w.get(symbol), new_w.get(symbol)
        if a is None:
            rows.append(f"- {symbol}: new, now {b}%")
        elif b is None:
            rows.append(f"- {symbol}: sold (was {a}%)")
        else:
            rows.append(f"- {symbol}: {a}% -> {b}% ({b - a:+.1f} points)")
    return "\n".join([
        f"\nCHANGES SINCE THE LAST ANALYSIS ({str(previous.get('date', '?'))[:10]}), already calculated:",
        f"- Total value: EGP {before:,.0f} -> EGP {now:,.0f} ({change})",
        f"- Stocks, share of everything: {previous.get('stocks_share', 0)}% -> {stocks_share(portfolio)}%",
        "- Each stock's share of the money in stocks:",
        *rows,
    ])
