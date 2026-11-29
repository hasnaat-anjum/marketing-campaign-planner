"""Budget reallocation planner.

Given a total monthly budget, suggest moving money from underperforming
campaigns to top performers, with exact dollar amounts and the projected
extra revenue.

Rules:
- A campaign can only DONATE if it has enough data (>= 2 weeks of results
  and >= 20 clicks) and is underperforming (verdict Fix or Pause, or ROAS
  below its target). It gives up 25% of its budget.
- A campaign can only RECEIVE if its verdict is Scale (ROAS at least 20%
  above target, or ROAS >= 2 with no target). The pool is split between
  receivers in proportion to their ROAS.
- A campaign with too little data is never a donor — it is listed in
  ``skipped`` with the reason, so the planner says so explicitly instead
  of quietly moving its money.
- Projected extra revenue = receiver money x receiver ROAS, minus donor
  money x donor ROAS (the revenue that money would have earned where it was).
"""

from .metrics import aggregate, verdict
from .money import format_money

DONOR_SHARE = 0.25  # donors give up 25% of their budget
MIN_WEEKS = 2
MIN_CLICKS = 20


def plan_reallocation(store, total_budget_cents, as_of=None):
    """Return a reallocation plan dict.

    ``plan`` is a list of moves ``{"from": name, "to": name,
    "amount_cents": n}``; ``skipped`` lists campaigns left untouched and
    why; ``projected_extra_revenue_cents`` is the net revenue gain.
    """
    donors = []
    receivers = []
    skipped = []
    for campaign in store.list_campaigns():
        rows = store.results_for(campaign["id"])
        totals = aggregate(rows)
        text, _reason = verdict(totals, campaign)
        if totals["weeks"] < MIN_WEEKS or totals["clicks"] < MIN_CLICKS:
            skipped.append({
                "campaign": campaign["name"],
                "reason": "too little data (%d week(s), %d clicks) — need at "
                          "least %d weeks and %d clicks" % (
                              totals["weeks"], totals["clicks"], MIN_WEEKS, MIN_CLICKS),
            })
            continue
        if text in ("Fix", "Pause"):
            donors.append((campaign, totals))
        elif text == "Scale":
            receivers.append((campaign, totals))
        else:
            skipped.append({
                "campaign": campaign["name"],
                "reason": "verdict is %s — performing as expected, no move" % text,
            })

    if not donors:
        return {
            "total_budget_cents": total_budget_cents, "pool_cents": 0,
            "moves": [], "donors": [], "receivers": [], "skipped": skipped,
            "projected_extra_revenue_cents": 0,
            "note": "No underperforming campaign to move money from.",
        }
    if not receivers:
        return {
            "total_budget_cents": total_budget_cents, "pool_cents": 0,
            "moves": [], "donors": [], "receivers": [], "skipped": skipped,
            "projected_extra_revenue_cents": 0,
            "note": "No top-performing campaign to move money to.",
        }

    pool = sum(int(round(c["budget_cents"] * DONOR_SHARE)) for c, _t in donors)
    # Split the pool between receivers in proportion to their ROAS.
    weights = []
    for campaign, totals in receivers:
        roas = totals["roas"] or 0.0
        weights.append(max(roas, 0.01))
    weight_total = sum(weights)
    shares = [int(round(pool * w / weight_total)) for w in weights]
    # Fix rounding drift so shares sum exactly to the pool.
    shares[-1] += pool - sum(shares)

    moves = []
    gained = 0
    for (campaign, totals), share in zip(receivers, shares):
        if share <= 0:
            continue
        moves.append({
            "from": "reallocation pool", "to": campaign["name"],
            "amount_cents": share,
        })
        gained += int(round(share * (totals["roas"] or 0.0)))
    lost = 0
    donor_moves = []
    for campaign, totals in donors:
        amount = int(round(campaign["budget_cents"] * DONOR_SHARE))
        donor_moves.append({
            "from": campaign["name"], "to": "reallocation pool",
            "amount_cents": amount,
        })
        lost += int(round(amount * (totals["roas"] or 0.0)))
    # Present donor -> receiver as one move per donor/receiver pair is noisy;
    # keep the plan readable: list donor contributions, then receiver shares.
    plan = donor_moves + moves
    return {
        "total_budget_cents": total_budget_cents,
        "pool_cents": pool,
        "moves": plan,
        "donors": [{"campaign": c["name"], "amount_cents": int(round(c["budget_cents"] * DONOR_SHARE))} for c, _t in donors],
        "receivers": [{"campaign": c["name"], "amount_cents": s} for (c, _t), s in zip(receivers, shares) if s > 0],
        "skipped": skipped,
        "projected_extra_revenue_cents": gained - lost,
        "note": "Move %s from %d underperforming campaign(s) to %d top "
                "performer(s); projected extra revenue %s." % (
                    format_money(pool), len(donors), len(receivers),
                    format_money(gained - lost)),
    }
