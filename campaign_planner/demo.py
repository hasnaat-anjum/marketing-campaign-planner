"""Demo dataset: 6 campaigns across 4 channels, 4 weeks of realistic
weekly results (November 2026). Used by ``campaign seed`` and by the
sample reports in examples/.

Hand-checked totals (see README):
- Total spend $5,600.00, total revenue $16,300.00, blended ROAS 2.91x
- Best ROAS: Google Brand Search, 8.00x. Worst: LinkedIn B2B Leads, 1.09x
"""

from .money import dollars_to_cents

DEMO_CAMPAIGNS = [
    {
        "name": "Google Search — Sneakers", "channel": "Google Ads",
        "status": "live", "start_date": "2026-11-02", "end_date": "2026-11-30",
        "budget": "2000", "goal": "sales", "target_cpa": "25",
        "target_roas": 3.0, "gross_margin_pct": 40.0, "avg_order_value": "80",
    },
    {
        "name": "Meta Spring Sale", "channel": "Meta",
        "status": "live", "start_date": "2026-11-02", "end_date": "2026-11-30",
        "budget": "1500", "goal": "sales", "target_cpa": "20",
        "target_roas": 2.5, "gross_margin_pct": 35.0, "avg_order_value": "60",
    },
    {
        "name": "TikTok Viral Launch", "channel": "TikTok",
        "status": "live", "start_date": "2026-11-02", "end_date": "2026-11-30",
        "budget": "800", "goal": "traffic", "target_cpa": "15",
        "target_roas": 2.0, "gross_margin_pct": 50.0, "avg_order_value": "70",
    },
    {
        "name": "Email Welcome Series", "channel": "Email",
        "status": "live", "start_date": "2026-11-02", "end_date": "2026-11-30",
        "budget": "300", "goal": "leads", "target_cpa": "5",
        "target_roas": 4.0, "gross_margin_pct": 60.0, "avg_order_value": "30",
    },
    {
        "name": "LinkedIn B2B Leads", "channel": "LinkedIn",
        "status": "live", "start_date": "2026-11-02", "end_date": "2026-11-30",
        "budget": "1200", "goal": "leads", "target_cpa": "60",
        "target_roas": 1.5, "gross_margin_pct": 70.0, "avg_order_value": "80",
    },
    {
        "name": "Google Brand Search", "channel": "Google Ads",
        "status": "live", "start_date": "2026-11-02", "end_date": "2026-11-30",
        "budget": "500", "goal": "sales", "target_cpa": "10",
        "target_roas": 5.0, "gross_margin_pct": 40.0, "avg_order_value": "80",
    },
]

# (campaign index, week, spend, impressions, clicks, conversions, revenue)
DEMO_WEEKS = ["2026-11-02", "2026-11-09", "2026-11-16", "2026-11-23"]
DEMO_RESULTS = [
    # Google Search — Sneakers: $450/wk, 675 clicks, 18 conv, $1,440 revenue
    (0, 0, "450", 22500, 675, 18, "1440"), (0, 1, "450", 22500, 675, 18, "1440"),
    (0, 2, "450", 22500, 675, 18, "1440"), (0, 3, "450", 22500, 675, 18, "1440"),
    # Meta Spring Sale: $337.50/wk, 900 clicks, 13/14 conv, $810 revenue
    (1, 0, "337.50", 30000, 900, 13, "810"), (1, 1, "337.50", 30000, 900, 14, "810"),
    (1, 2, "337.50", 30000, 900, 13, "810"), (1, 3, "337.50", 30000, 900, 14, "810"),
    # TikTok Viral Launch: $175/wk, 1,250 clicks, 5 conv, $350 revenue
    (2, 0, "175", 50000, 1250, 5, "350"), (2, 1, "175", 50000, 1250, 5, "350"),
    (2, 2, "175", 50000, 1250, 5, "350"), (2, 3, "175", 50000, 1250, 5, "350"),
    # Email Welcome Series: $62.50/wk, 300 clicks, 12/13 conv, $375 revenue
    (3, 0, "62.50", 10000, 300, 12, "375"), (3, 1, "62.50", 10000, 300, 13, "375"),
    (3, 2, "62.50", 10000, 300, 12, "375"), (3, 3, "62.50", 10000, 300, 13, "375"),
    # LinkedIn B2B Leads: $275/wk, 150 clicks, 3/4 conv, $300 revenue
    (4, 0, "275", 7500, 150, 3, "300"), (4, 1, "275", 7500, 150, 4, "300"),
    (4, 2, "275", 7500, 150, 4, "300"), (4, 3, "275", 7500, 150, 4, "300"),
    # Google Brand Search: $100/wk, 500 clicks, 10 conv, $800 revenue
    (5, 0, "100", 12500, 500, 10, "800"), (5, 1, "100", 12500, 500, 10, "800"),
    (5, 2, "100", 12500, 500, 10, "800"), (5, 3, "100", 12500, 500, 10, "800"),
]


def seed_store(store):
    """Load the demo dataset into an empty store. Returns (campaigns, rows)."""
    if store.list_campaigns():
        raise ValueError("store already has campaigns — seed into an empty store")
    created = []
    for spec in DEMO_CAMPAIGNS:
        created.append(store.add_campaign(
            name=spec["name"], channel=spec["channel"], status=spec["status"],
            start_date=spec["start_date"], end_date=spec["end_date"],
            budget_cents=dollars_to_cents(spec["budget"]), goal=spec["goal"],
            target_cpa_cents=dollars_to_cents(spec["target_cpa"]),
            target_roas=spec["target_roas"],
            gross_margin_pct=spec["gross_margin_pct"],
            avg_order_value_cents=dollars_to_cents(spec["avg_order_value"]),
        ))
    rows = 0
    for index, week_no, spend, impressions, clicks, conv, revenue in DEMO_RESULTS:
        store.log_result(
            created[index]["id"], DEMO_WEEKS[week_no],
            dollars_to_cents(spend), impressions, clicks, conv,
            dollars_to_cents(revenue),
        )
        rows += 1
    return created, rows
