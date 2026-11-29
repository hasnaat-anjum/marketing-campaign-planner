"""Metrics engine: CTR, CPC, CPA, ROAS, conversion rate, break-even ROAS,
pacing and the per-campaign verdict.

Every function returns ``None`` for a metric whose denominator is zero
instead of raising or returning a misleading zero — a campaign with no
clicks has no CPC, not a $0 CPC. Callers format ``None`` as "n/a".
"""

from datetime import date

# Pacing bands: projected month-end spend as a share of budget.
PACE_ON_TRACK_LOW = 0.90
PACE_ON_TRACK_HIGH = 1.10
PACE_WARNING = 1.20


def safe_div(numerator, denominator):
    """Divide, returning None when the denominator is zero."""
    if not denominator:
        return None
    return numerator / denominator


def ctr(clicks, impressions):
    """Click-through rate as a percentage (e.g. 3.0 means 3%)."""
    ratio = safe_div(clicks, impressions)
    return None if ratio is None else ratio * 100.0


def cpc_cents(spend_cents, clicks):
    """Cost per click in cents, or None with no clicks."""
    ratio = safe_div(spend_cents, clicks)
    return None if ratio is None else ratio


def cpa_cents(spend_cents, conversions):
    """Cost per acquisition/conversion in cents, or None with none."""
    ratio = safe_div(spend_cents, conversions)
    return None if ratio is None else ratio


def roas(revenue_cents, spend_cents):
    """Return on ad spend as a multiple (e.g. 3.2 means $3.20 back per $1)."""
    return safe_div(revenue_cents, spend_cents)


def conversion_rate(conversions, clicks):
    """Conversion rate as a percentage, or None with no clicks."""
    ratio = safe_div(conversions, clicks)
    return None if ratio is None else ratio * 100.0


def cost_per_lead_cents(spend_cents, conversions):
    """Cost per lead — same math as CPA; kept as its own name for reports."""
    return cpa_cents(spend_cents, conversions)


def breakeven_roas(gross_margin_pct):
    """Break-even ROAS from gross margin %.

    If you keep 40 cents of every revenue dollar, you break even when
    ROAS is 1 / 0.40 = 2.5. Returns None for a margin of 0 or below,
    and for a margin of 100% or more (you cannot spend more than you keep).
    """
    if gross_margin_pct is None:
        return None
    margin = float(gross_margin_pct) / 100.0
    if margin <= 0 or margin >= 1:
        return None
    return 1.0 / margin


def aggregate(results):
    """Sum a list of weekly result dicts into one totals dict + metrics."""
    totals = {
        "spend_cents": sum(r["spend_cents"] for r in results),
        "impressions": sum(r["impressions"] for r in results),
        "clicks": sum(r["clicks"] for r in results),
        "conversions": sum(r["conversions"] for r in results),
        "revenue_cents": sum(r["revenue_cents"] for r in results),
        "weeks": len({r["week"] for r in results}),
    }
    totals["ctr_pct"] = ctr(totals["clicks"], totals["impressions"])
    totals["cpc_cents"] = cpc_cents(totals["spend_cents"], totals["clicks"])
    totals["cpa_cents"] = cpa_cents(totals["spend_cents"], totals["conversions"])
    totals["roas"] = roas(totals["revenue_cents"], totals["spend_cents"])
    totals["conversion_rate_pct"] = conversion_rate(
        totals["conversions"], totals["clicks"]
    )
    return totals


def pacing(budget_cents, spend_cents, start, end, as_of):
    """Compare spend-to-date against the budget share that time allows.

    ``start``/``end``/``as_of`` are ``datetime.date`` objects. Returns a dict
    with the elapsed fraction of the campaign, the budget share that should
    have been spent by now, the projected end-of-campaign spend, and a
    status: "on track", "underspending" or "overspending".
    """
    if budget_cents <= 0:
        return {
            "elapsed_pct": 0.0, "expected_spend_cents": 0,
            "projected_spend_cents": spend_cents, "status": "on track",
            "projected_vs_budget": None,
        }
    total_days = max((end - start).days, 1)
    if as_of <= start:
        elapsed = 0.0
    elif as_of >= end:
        elapsed = 1.0
    else:
        elapsed = (as_of - start).days / total_days
    expected = int(round(budget_cents * elapsed))
    projected = int(round(spend_cents / elapsed)) if elapsed > 0 else spend_cents
    ratio = projected / budget_cents if budget_cents else None
    if ratio is None or PACE_ON_TRACK_LOW <= ratio <= PACE_ON_TRACK_HIGH:
        status = "on track"
    elif ratio < PACE_ON_TRACK_LOW:
        status = "underspending"
    else:
        status = "overspending"
    return {
        "elapsed_pct": elapsed * 100.0,
        "expected_spend_cents": expected,
        "projected_spend_cents": projected,
        "projected_vs_budget": ratio,
        "status": status,
    }


def verdict(totals, campaign):
    """One verdict per campaign: Scale / Keep / Fix / Pause, plus a reason.

    Rules, in order (targets are the campaign's own target CPA / ROAS):
    1. Too little data (< 2 weeks of results or < 20 clicks) -> Keep, so a
       new campaign is never killed before it has signal.
    2. ROAS below target AND CPA above target -> Pause (losing on both).
    3. ROAS below 70% of target -> Pause (severely underperforming).
    4. ROAS at or above target but CPA above target -> Fix (traffic works,
       the cost side does not).
    5. ROAS at least 20% above target -> Scale.
    6. ROAS at or above target -> Keep.
    7. ROAS below target -> Fix.
    8. No ROAS target: CPA decides (at target -> Keep, >125% of target
       -> Pause, otherwise Fix); with no targets at all, ROAS decides
       (>= 2 Scale, >= 1 Keep, otherwise Fix; no conversions -> Fix).
    A pacing warning (projected spend > 120% of budget) is appended to the
    reason when pacing data is supplied in ``totals["pacing"]``.
    """
    weeks = totals.get("weeks", 0)
    clicks = totals.get("clicks", 0)
    camp_roas = totals.get("roas")
    camp_cpa = totals.get("cpa_cents")
    target_roas = campaign.get("target_roas")
    target_cpa = campaign.get("target_cpa_cents")
    pacing_info = totals.get("pacing")

    if weeks < 2 or clicks < 20:
        verdict_text, reason = (
            "Keep",
            "Not enough data yet (%d week(s), %d clicks) — keep running "
            "to gather signal before judging it." % (weeks, clicks),
        )
    elif target_roas is not None and camp_roas is not None and target_cpa is not None and camp_cpa is not None and camp_roas < target_roas and camp_cpa > target_cpa:
        verdict_text, reason = (
            "Pause",
            "ROAS %.2f is below the %.2f target and CPA is above target — "
            "losing on both efficiency and cost." % (camp_roas, target_roas),
        )
    elif target_roas is not None and camp_roas is not None and camp_roas < 0.7 * target_roas:
        verdict_text, reason = (
            "Pause",
            "ROAS %.2f is under 70%% of the %.2f target — severely "
            "underperforming." % (camp_roas, target_roas),
        )
    elif target_roas is not None and camp_roas is not None and camp_roas >= target_roas and target_cpa is not None and camp_cpa is not None and camp_cpa > target_cpa:
        verdict_text, reason = (
            "Fix",
            "ROAS %.2f meets the %.2f target but CPA is above target — "
            "fix targeting or landing page before scaling." % (camp_roas, target_roas),
        )
    elif target_roas is not None and camp_roas is not None and camp_roas >= 1.2 * target_roas:
        verdict_text, reason = (
            "Scale",
            "ROAS %.2f beats the %.2f target by 20%% or more — put more "
            "budget behind it." % (camp_roas, target_roas),
        )
    elif target_roas is not None and camp_roas is not None and camp_roas >= target_roas:
        verdict_text, reason = (
            "Keep",
            "ROAS %.2f meets the %.2f target — hold steady." % (camp_roas, target_roas),
        )
    elif target_roas is not None and camp_roas is not None:
        verdict_text, reason = (
            "Fix",
            "ROAS %.2f is below the %.2f target — fix creative, targeting "
            "or offer before spending more." % (camp_roas, target_roas),
        )
    elif target_cpa is not None and camp_cpa is not None:
        if camp_cpa <= target_cpa:
            verdict_text, reason = "Keep", "CPA is at or below target — hold steady."
        elif camp_cpa > 1.25 * target_cpa:
            verdict_text, reason = (
                "Pause",
                "CPA is more than 25%% above target — pause and rework it.",
            )
        else:
            verdict_text, reason = (
                "Fix",
                "CPA is above target — fix targeting or landing page.",
            )
    elif camp_roas is not None:
        if camp_roas >= 2.0:
            verdict_text, reason = "Scale", "ROAS %.2f with no target set — worth scaling." % camp_roas
        elif camp_roas >= 1.0:
            verdict_text, reason = "Keep", "ROAS %.2f covers spend — hold steady." % camp_roas
        else:
            verdict_text, reason = "Fix", "ROAS %.2f is below 1.0 — losing money, fix it." % camp_roas
    else:
        verdict_text, reason = (
            "Fix",
            "No revenue or conversions recorded yet — fix tracking or the offer.",
        )

    if pacing_info and pacing_info.get("projected_vs_budget") is not None and pacing_info["projected_vs_budget"] > PACE_WARNING:
        reason += " Warning: pacing projects %.0f%% of budget — overspending." % (
            pacing_info["projected_vs_budget"] * 100.0
        )
    return verdict_text, reason
