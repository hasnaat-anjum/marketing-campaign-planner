"""Command-line interface.

Usage: python -m campaign_planner [--store FILE] <command> [options]

Commands: campaign add/list/show/update/delete, log, import-csv, dashboard,
report, export, reallocate, utm, alerts, seed.
Run ``python -m campaign_planner <command> --help`` for details.
No network calls, no API keys — everything is local.
"""

import argparse
import sys
from datetime import date

from . import __version__
from .alerts import generate_alerts
from .demo import seed_store
from .importer import import_csv
from .money import dollars_to_cents, format_money
from .reallocate import plan_reallocation
from .reports import (
    campaign_report_html, campaign_report_markdown, campaign_summary,
    dashboard_text, export_csv, export_json,
)
from .store import CHANNELS, GOALS, STATUSES, Store, parse_date
from .utm import build_utm_url


def _today(args):
    return parse_date(args.as_of, "--as-of") if getattr(args, "as_of", None) else date.today()


def _money_or_none(text):
    return None if text is None else dollars_to_cents(text)


def _float_or_none(text):
    return None if text is None else float(text)


def _open_store(args):
    return Store(args.store)


def cmd_campaign_add(args):
    store = _open_store(args)
    campaign = store.add_campaign(
        name=args.name, channel=args.channel, status=args.status,
        start_date=args.start, end_date=args.end,
        budget_cents=dollars_to_cents(args.budget), goal=args.goal,
        target_cpa_cents=_money_or_none(args.target_cpa),
        target_roas=_float_or_none(args.target_roas),
        gross_margin_pct=_float_or_none(args.margin),
        avg_order_value_cents=_money_or_none(args.aov),
    )
    print("Added campaign %s (id: %s)" % (campaign["name"], campaign["id"]))
    return 0


def cmd_campaign_list(args):
    store = _open_store(args)
    campaigns = store.list_campaigns(channel=args.channel, status=args.status)
    if not campaigns:
        print("No campaigns yet.")
        return 0
    print("%-28s %-12s %-10s %-12s %10s  %s" % (
        "NAME", "CHANNEL", "STATUS", "PERIOD", "BUDGET", "GOAL"))
    for c in campaigns:
        print("%-28s %-12s %-10s %s-%s %10s  %s" % (
            c["name"][:28], c["channel"], c["status"],
            c["start_date"][5:], c["end_date"][5:],
            format_money(c["budget_cents"]), c["goal"]))
    return 0


def cmd_campaign_show(args):
    store = _open_store(args)
    campaign = store.get_campaign(args.campaign)
    if campaign is None:
        print("Error: no campaign named %r" % args.campaign, file=sys.stderr)
        return 1
    as_of = _today(args)
    summary = campaign_summary(store, campaign, as_of)
    print("Campaign: %s (id: %s)" % (campaign["name"], campaign["id"]))
    print("  Channel: %s   Status: %s   Goal: %s" % (
        campaign["channel"], campaign["status"], campaign["goal"]))
    print("  Period: %s to %s   Budget: %s" % (
        campaign["start_date"], campaign["end_date"],
        format_money(campaign["budget_cents"])))
    print("  Target CPA: %s   Target ROAS: %s   Break-even ROAS: %s" % (
        format_money(campaign["target_cpa_cents"]) if campaign.get("target_cpa_cents") else "n/a",
        ("%.2fx" % campaign["target_roas"]) if campaign.get("target_roas") else "n/a",
        ("%.2fx" % summary["breakeven_roas"]) if summary["breakeven_roas"] else "n/a"))
    print("  Spend: %s   Revenue: %s   ROAS: %s" % (
        format_money(summary["spend_cents"]), format_money(summary["revenue_cents"]),
        "%.2fx" % summary["roas"] if summary["roas"] is not None else "n/a"))
    print("  Impressions: %s   Clicks: %s   Conversions: %s" % (
        format(summary["impressions"], ","), format(summary["clicks"], ","),
        format(summary["conversions"], ",")))
    print("  CTR: %s   CPC: %s   CPA: %s" % (
        ("%.2f%%" % summary["ctr_pct"]) if summary["ctr_pct"] is not None else "n/a",
        format_money(int(round(summary["cpc_cents"]))) if summary["cpc_cents"] is not None else "n/a",
        format_money(int(round(summary["cpa_cents"]))) if summary["cpa_cents"] is not None else "n/a"))
    print("  Pacing: %s (projected %s of %s budget)" % (
        summary["pacing"]["status"],
        format_money(summary["pacing"]["projected_spend_cents"]),
        format_money(campaign["budget_cents"])))
    print("  Verdict: %s — %s" % (summary["verdict"], summary["verdict_reason"]))
    return 0


def cmd_campaign_update(args):
    store = _open_store(args)
    fields = {
        "name": args.name, "channel": args.channel, "status": args.status,
        "start_date": args.start, "end_date": args.end, "goal": args.goal,
    }
    if args.budget is not None:
        fields["budget_cents"] = dollars_to_cents(args.budget)
    if args.target_cpa is not None:
        fields["target_cpa_cents"] = dollars_to_cents(args.target_cpa)
    if args.target_roas is not None:
        fields["target_roas"] = float(args.target_roas)
    if args.margin is not None:
        fields["gross_margin_pct"] = float(args.margin)
    if args.aov is not None:
        fields["avg_order_value_cents"] = dollars_to_cents(args.aov)
    try:
        campaign = store.update_campaign(args.campaign, **fields)
    except ValueError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1
    print("Updated campaign %s" % campaign["name"])
    return 0


def cmd_campaign_delete(args):
    store = _open_store(args)
    try:
        campaign = store.delete_campaign(args.campaign)
    except ValueError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1
    print("Deleted campaign %s and its results" % campaign["name"])
    return 0


def cmd_log(args):
    store = _open_store(args)
    try:
        store.log_result(
            args.campaign, args.week, dollars_to_cents(args.spend),
            args.impressions, args.clicks, args.conversions,
            dollars_to_cents(args.revenue),
        )
    except ValueError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1
    print("Logged week %s for %s" % (args.week, args.campaign))
    return 0


def cmd_import_csv(args):
    store = _open_store(args)
    try:
        result = import_csv(store, args.file)
    except FileNotFoundError:
        print("Error: file not found: %s" % args.file, file=sys.stderr)
        return 1
    print("Imported %d row(s)." % result["imported"])
    for error in result["errors"]:
        print("  skipped: %s" % error)
    return 0


def cmd_dashboard(args):
    store = _open_store(args)
    print(dashboard_text(store, _today(args)), end="")
    return 0


def cmd_report(args):
    store = _open_store(args)
    campaign = store.get_campaign(args.campaign)
    if campaign is None:
        print("Error: no campaign named %r" % args.campaign, file=sys.stderr)
        return 1
    as_of = _today(args)
    if args.format == "html":
        text = campaign_report_html(store, campaign, as_of)
    else:
        text = campaign_report_markdown(store, campaign, as_of)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text)
        print("Wrote %s" % args.output)
    else:
        print(text, end="")
    return 0


def cmd_export(args):
    store = _open_store(args)
    text = export_csv(store) if args.format == "csv" else export_json(store)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text)
        print("Wrote %s" % args.output)
    else:
        print(text, end="")
    return 0


def cmd_reallocate(args):
    store = _open_store(args)
    plan = plan_reallocation(store, dollars_to_cents(args.budget))
    print("Budget reallocation plan — total monthly budget %s" % format_money(plan["total_budget_cents"]))
    print("Pool to move: %s" % format_money(plan["pool_cents"]))
    if plan["donors"]:
        print("Take from:")
        for donor in plan["donors"]:
            print("  - %s: %s" % (donor["campaign"], format_money(donor["amount_cents"])))
    if plan["receivers"]:
        print("Give to:")
        for receiver in plan["receivers"]:
            print("  - %s: %s" % (receiver["campaign"], format_money(receiver["amount_cents"])))
    if plan["skipped"]:
        print("Left alone:")
        for item in plan["skipped"]:
            print("  - %s: %s" % (item["campaign"], item["reason"]))
    print("Projected extra revenue: %s" % format_money(plan["projected_extra_revenue_cents"]))
    print(plan["note"])
    return 0


def cmd_utm(args):
    try:
        url = build_utm_url(args.url, args.source, args.medium, args.campaign,
                            term=args.term, content=args.content)
    except ValueError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1
    print(url)
    return 0


def cmd_alerts(args):
    store = _open_store(args)
    alerts = generate_alerts(store, _today(args))
    if not alerts:
        print("No alerts — everything looks healthy.")
        return 0
    for alert in alerts:
        print("[%s] %s: %s" % (alert["level"].upper(), alert["campaign"], alert["message"]))
    return 0


def cmd_seed(args):
    store = _open_store(args)
    try:
        campaigns, rows = seed_store(store)
    except ValueError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1
    print("Seeded %d campaigns with %d weekly result rows." % (len(campaigns), rows))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="campaign-planner",
        description="Plan campaigns, track weekly results, forecast pacing "
                    "and produce client-ready reports. Local only.")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    parser.add_argument("--store", default="campaigns.json",
                        help="path to the JSON store (default: campaigns.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    camp = sub.add_parser("campaign", help="manage campaigns")
    camp_sub = camp.add_subparsers(dest="campaign_command", required=True)
    add = camp_sub.add_parser("add", help="add a campaign")
    add.add_argument("name"); add.add_argument("--channel", required=True, choices=CHANNELS)
    add.add_argument("--status", default="planning", choices=STATUSES)
    add.add_argument("--start", required=True, help="start date YYYY-MM-DD")
    add.add_argument("--end", required=True, help="end date YYYY-MM-DD")
    add.add_argument("--budget", required=True, help="budget in dollars, e.g. 2000")
    add.add_argument("--goal", default="sales", choices=GOALS)
    add.add_argument("--target-cpa", help="target cost per acquisition in dollars")
    add.add_argument("--target-roas", type=float, help="target ROAS, e.g. 3.0")
    add.add_argument("--margin", type=float, help="gross margin %% for break-even ROAS")
    add.add_argument("--aov", help="average order value in dollars")
    add.set_defaults(func=cmd_campaign_add)

    lst = camp_sub.add_parser("list", help="list campaigns")
    lst.add_argument("--channel", choices=CHANNELS)
    lst.add_argument("--status", choices=STATUSES)
    lst.set_defaults(func=cmd_campaign_list)

    show = camp_sub.add_parser("show", help="show one campaign with metrics")
    show.add_argument("campaign"); show.add_argument("--as-of")
    show.set_defaults(func=cmd_campaign_show)

    upd = camp_sub.add_parser("update", help="update a campaign")
    upd.add_argument("campaign")
    upd.add_argument("--name"); upd.add_argument("--channel", choices=CHANNELS)
    upd.add_argument("--status", choices=STATUSES)
    upd.add_argument("--start"); upd.add_argument("--end")
    upd.add_argument("--budget"); upd.add_argument("--goal", choices=GOALS)
    upd.add_argument("--target-cpa"); upd.add_argument("--target-roas", type=float)
    upd.add_argument("--margin", type=float); upd.add_argument("--aov")
    upd.set_defaults(func=cmd_campaign_update)

    dele = camp_sub.add_parser("delete", help="delete a campaign and its results")
    dele.add_argument("campaign")
    dele.set_defaults(func=cmd_campaign_delete)

    log = sub.add_parser("log", help="log one week of results for a campaign")
    log.add_argument("campaign"); log.add_argument("--week", required=True)
    log.add_argument("--spend", required=True, help="spend in dollars")
    log.add_argument("--impressions", required=True, type=int)
    log.add_argument("--clicks", required=True, type=int)
    log.add_argument("--conversions", required=True, type=int)
    log.add_argument("--revenue", required=True, help="revenue in dollars")
    log.set_defaults(func=cmd_log)

    imp = sub.add_parser("import-csv", help="import weekly results from a CSV file")
    imp.add_argument("file")
    imp.set_defaults(func=cmd_import_csv)

    dash = sub.add_parser("dashboard", help="show totals, per-channel rollup, alerts")
    dash.add_argument("--as-of")
    dash.set_defaults(func=cmd_dashboard)

    rep = sub.add_parser("report", help="client-ready report for one campaign")
    rep.add_argument("campaign")
    rep.add_argument("--format", choices=["md", "html"], default="md")
    rep.add_argument("--output"); rep.add_argument("--as-of")
    rep.set_defaults(func=cmd_report)

    exp = sub.add_parser("export", help="export all results as CSV or JSON")
    exp.add_argument("--format", choices=["csv", "json"], default="csv")
    exp.add_argument("--output")
    exp.set_defaults(func=cmd_export)

    rea = sub.add_parser("reallocate", help="suggest budget moves between campaigns")
    rea.add_argument("--budget", required=True, help="total monthly budget in dollars")
    rea.set_defaults(func=cmd_reallocate)

    utm = sub.add_parser("utm", help="build a tracked UTM link")
    utm.add_argument("url"); utm.add_argument("--source", required=True)
    utm.add_argument("--medium", required=True); utm.add_argument("--campaign", required=True)
    utm.add_argument("--term"); utm.add_argument("--content")
    utm.set_defaults(func=cmd_utm)

    alerts = sub.add_parser("alerts", help="show pacing, ending-soon and ROAS alerts")
    alerts.add_argument("--as-of")
    alerts.set_defaults(func=cmd_alerts)

    seed = sub.add_parser("seed", help="load the 6-campaign demo dataset")
    seed.set_defaults(func=cmd_seed)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
