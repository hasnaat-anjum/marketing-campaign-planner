"""Alerts: the things a marketer should not have to remember to check.

- Overspend pacing: projected spend above 110% of budget.
- Campaign ending in under 7 days with unspent budget.
- No results logged in 14 days for a live campaign.
- ROAS below target for 2 or more consecutive weeks.
"""

from datetime import timedelta

from .metrics import aggregate, pacing
from .store import parse_date


def generate_alerts(store, as_of):
    """Return a list of ``{"level": "warning"|"info", "campaign": name,
    "message": str}`` alerts for the given date."""
    alerts = []
    for campaign in store.list_campaigns():
        rows = store.results_for(campaign["id"])
        totals = aggregate(rows)
        start = parse_date(campaign["start_date"], "start_date")
        end = parse_date(campaign["end_date"], "end_date")
        name = campaign["name"]

        # 1. Overspend pacing (live / planning campaigns only).
        if campaign["status"] in ("live", "planning") and totals["spend_cents"]:
            pace = pacing(
                campaign["budget_cents"], totals["spend_cents"], start, end, as_of
            )
            if pace["projected_vs_budget"] and pace["projected_vs_budget"] > 1.10:
                alerts.append({
                    "level": "warning", "campaign": name,
                    "message": "Overspending: pacing projects %.0f%% of the "
                               "budget by %s." % (
                                   pace["projected_vs_budget"] * 100, end),
                })

        # 2. Ending soon with unspent budget.
        days_left = (end - as_of).days
        unspent = campaign["budget_cents"] - totals["spend_cents"]
        if 0 <= days_left < 7 and unspent > 0:
            alerts.append({
                "level": "info", "campaign": name,
                "message": "Ends in %d day(s) with unspent budget — "
                           "reallocate or extend it." % days_left,
            })

        # 3. No results in 14 days for a live campaign.
        if campaign["status"] == "live":
            last = store.last_result_week(campaign["id"])
            if last is None:
                if (as_of - start).days >= 14:
                    alerts.append({
                        "level": "warning", "campaign": name,
                        "message": "Live for 14+ days with no results logged — "
                                   "check tracking.",
                    })
            elif (as_of - last).days >= 14:
                alerts.append({
                    "level": "warning", "campaign": name,
                    "message": "No results logged in %d days (last week %s) — "
                               "check tracking." % ((as_of - last).days, last),
                })

        # 4. ROAS below target for 2+ consecutive weeks.
        target = campaign.get("target_roas")
        if target is not None and len(rows) >= 2:
            weekly_roas = []
            for row in rows:
                weekly_roas.append(aggregate([row])["roas"])
            below = 0
            for value in reversed(weekly_roas):
                if value is not None and value < target:
                    below += 1
                else:
                    break
            if below >= 2:
                alerts.append({
                    "level": "warning", "campaign": name,
                    "message": "ROAS below the %.2f target for %d consecutive "
                               "week(s) — review creative and targeting." % (target, below),
                })
    return alerts
