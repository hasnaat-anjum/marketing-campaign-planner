"""Reports: dashboard, per-campaign report (Markdown + HTML), exports.

All reports use real numbers from the store — no placeholders. The HTML
report is self-contained (inline CSS, no JavaScript) and draws simple bar
charts with inline SVG.
"""

import csv
import html
import io
import json

from .alerts import generate_alerts
from .metrics import aggregate, breakeven_roas, pacing, verdict
from .money import format_money
from .store import parse_date


def _fmt_pct(value, decimals=2):
    return "n/a" if value is None else "%.*f%%" % (decimals, value)


def _fmt_roas(value):
    return "n/a" if value is None else "%.2fx" % value


def _fmt_money_or_na(cents):
    return "n/a" if cents is None else format_money(int(round(cents)))


def campaign_summary(store, campaign, as_of):
    """Totals + metrics + pacing + verdict for one campaign."""
    rows = store.results_for(campaign["id"])
    totals = aggregate(rows)
    start = parse_date(campaign["start_date"], "start_date")
    end = parse_date(campaign["end_date"], "end_date")
    totals["pacing"] = pacing(
        campaign["budget_cents"], totals["spend_cents"], start, end, as_of
    )
    verdict_text, reason = verdict(totals, campaign)
    totals["verdict"] = verdict_text
    totals["verdict_reason"] = reason
    totals["breakeven_roas"] = breakeven_roas(campaign.get("gross_margin_pct"))
    return totals


def dashboard_text(store, as_of):
    """Plain-text dashboard: totals, per-channel rollup, alerts."""
    lines = ["MARKETING CAMPAIGN DASHBOARD — as of %s" % as_of, ""]
    campaigns = store.list_campaigns()
    if not campaigns:
        return "No campaigns yet. Add one with: campaign add --help\n"
    totals = aggregate(store.all_results())
    lines.append("TOTALS")
    lines.append("  Campaigns: %d" % len(campaigns))
    lines.append("  Total spend: %s" % format_money(totals["spend_cents"]))
    lines.append("  Total revenue: %s" % format_money(totals["revenue_cents"]))
    lines.append("  Blended ROAS: %s" % _fmt_roas(totals["roas"]))
    lines.append("  Impressions: %s" % format(totals["impressions"], ","))
    lines.append("  Clicks: %s" % format(totals["clicks"], ","))
    lines.append("  Conversions: %s" % format(totals["conversions"], ","))
    lines.append("  Blended CPA: %s" % _fmt_money_or_na(totals["cpa_cents"]))
    lines.append("  CTR: %s" % _fmt_pct(totals["ctr_pct"]))
    lines.append("")
    lines.append("PER CHANNEL")
    channels = {}
    for campaign in campaigns:
        channels.setdefault(campaign["channel"], []).append(campaign)
    for channel in sorted(channels):
        rows = []
        for campaign in channels[channel]:
            rows.extend(store.results_for(campaign["id"]))
        ch = aggregate(rows)
        lines.append("  %-12s spend %s  revenue %s  ROAS %s  CPA %s" % (
            channel, format_money(ch["spend_cents"]),
            format_money(ch["revenue_cents"]), _fmt_roas(ch["roas"]),
            _fmt_money_or_na(ch["cpa_cents"])))
    lines.append("")
    lines.append("CAMPAIGNS")
    for campaign in campaigns:
        summary = campaign_summary(store, campaign, as_of)
        lines.append("  %-28s %-12s %s  spend %s / %s  ROAS %s  [%s]" % (
            campaign["name"][:28], campaign["channel"],
            campaign["status"], format_money(summary["spend_cents"]),
            format_money(campaign["budget_cents"]),
            _fmt_roas(summary["roas"]), summary["verdict"]))
        lines.append("      %s" % summary["verdict_reason"])
    lines.append("")
    alerts = generate_alerts(store, as_of)
    lines.append("ALERTS (%d)" % len(alerts))
    if not alerts:
        lines.append("  None — everything looks healthy.")
    for alert in alerts:
        lines.append("  [%s] %s: %s" % (
            alert["level"].upper(), alert["campaign"], alert["message"]))
    return "\n".join(lines) + "\n"


def campaign_report_markdown(store, campaign, as_of):
    """Client-ready Markdown report for one campaign."""
    summary = campaign_summary(store, campaign, as_of)
    rows = store.results_for(campaign["id"])
    esc = lambda s: str(s)
    lines = [
        "# Campaign Report: %s" % esc(campaign["name"]),
        "",
        "- Channel: %s" % esc(campaign["channel"]),
        "- Status: %s" % esc(campaign["status"]),
        "- Period: %s to %s" % (campaign["start_date"], campaign["end_date"]),
        "- Goal: %s" % esc(campaign["goal"]),
        "- Budget: %s" % format_money(campaign["budget_cents"]),
        "- Report date: %s" % as_of,
        "",
        "## Results",
        "",
        "| Metric | Value |",
        "|---|---|",
        "| Spend | %s |" % format_money(summary["spend_cents"]),
        "| Revenue | %s |" % format_money(summary["revenue_cents"]),
        "| ROAS | %s |" % _fmt_roas(summary["roas"]),
        "| Target ROAS | %s |" % (
            "%.2fx" % campaign["target_roas"] if campaign.get("target_roas") else "n/a"),
        "| Break-even ROAS | %s |" % (
            "%.2fx" % summary["breakeven_roas"] if summary["breakeven_roas"] else "n/a"),
        "| Impressions | %s |" % format(summary["impressions"], ","),
        "| Clicks | %s |" % format(summary["clicks"], ","),
        "| CTR | %s |" % _fmt_pct(summary["ctr_pct"]),
        "| CPC | %s |" % _fmt_money_or_na(summary["cpc_cents"]),
        "| Conversions | %s |" % format(summary["conversions"], ","),
        "| Conversion rate | %s |" % _fmt_pct(summary["conversion_rate_pct"]),
        "| CPA | %s |" % _fmt_money_or_na(summary["cpa_cents"]),
        "| Target CPA | %s |" % (
            format_money(campaign["target_cpa_cents"])
            if campaign.get("target_cpa_cents") else "n/a"),
        "",
        "## Verdict: %s" % summary["verdict"],
        "",
        summary["verdict_reason"],
        "",
        "## Pacing",
        "",
        "Spent %s of a %s budget; %.1f%% of the campaign period has elapsed. "
        "Projected spend at this pace: %s (%s)." % (
            format_money(summary["spend_cents"]),
            format_money(campaign["budget_cents"]),
            summary["pacing"]["elapsed_pct"],
            format_money(summary["pacing"]["projected_spend_cents"]),
            summary["pacing"]["status"]),
        "",
        "## Weekly breakdown",
        "",
        "| Week | Spend | Impressions | Clicks | Conversions | Revenue | ROAS |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        weekly = aggregate([row])
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            row["week"], format_money(row["spend_cents"]),
            format(row["impressions"], ","), format(row["clicks"], ","),
            format(row["conversions"], ","),
            format_money(row["revenue_cents"]), _fmt_roas(weekly["roas"])))
    if not rows:
        lines.append("| — | No results logged yet | | | | | |")
    lines.append("")
    lines.append("_Generated by Marketing Campaign Planner — free and open source._")
    return "\n".join(lines) + "\n"


def _svg_bars(labels_values, width=520, bar_height=22):
    """Simple horizontal bar chart as inline SVG (no JavaScript)."""
    max_value = max((v for _l, v in labels_values), default=0) or 1
    parts = ['<svg width="%d" height="%d" role="img">' % (
        width, len(labels_values) * (bar_height + 8) + 10)]
    for i, (label, value) in enumerate(labels_values):
        y = 10 + i * (bar_height + 8)
        bar_w = max(2, int((value / max_value) * (width - 180)))
        parts.append(
            '<text x="0" y="%d" font-size="12">%s</text>'
            '<rect x="150" y="%d" width="%d" height="%d" fill="#1e3a5f"/>'
            '<text x="%d" y="%d" font-size="12">%s</text>' % (
                y + 14, html.escape(label), y, bar_w, bar_height,
                155 + bar_w, y + 14, html.escape(format_money(value))))
    parts.append("</svg>")
    return "".join(parts)


def campaign_report_html(store, campaign, as_of):
    """Self-contained HTML report (inline CSS, no JavaScript)."""
    summary = campaign_summary(store, campaign, as_of)
    rows = store.results_for(campaign["id"])
    bars = _svg_bars([(r["week"], r["revenue_cents"]) for r in rows]) if rows else "<p>No results logged yet.</p>"
    week_rows = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            r["week"], format_money(r["spend_cents"]),
            format(r["impressions"], ","), format(r["clicks"], ","),
            format(r["conversions"], ","),
            format_money(r["revenue_cents"]),
            _fmt_roas(aggregate([r])["roas"]))
        for r in rows
    )
    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Campaign Report: {name}</title>
<style>
body{{font-family:Arial,Helvetica,sans-serif;max-width:760px;margin:32px auto;
padding:0 16px;color:#1a1a1a;line-height:1.5}}
h1{{color:#1e3a5f}} .verdict{{background:#eef3f9;border-left:4px solid #1e3a5f;
padding:12px 16px}} table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ccc;padding:8px;text-align:left}} th{{background:#1e3a5f;color:#fff}}
</style></head><body>
<h1>Campaign Report: {name}</h1>
<p>Channel: {channel} | Status: {status} | Period: {start} to {end} |
Goal: {goal} | Budget: {budget} | Report date: {as_of}</p>
<h2>Results</h2>
<table><tr><th>Metric</th><th>Value</th></tr>
<tr><td>Spend</td><td>{spend}</td></tr>
<tr><td>Revenue</td><td>{revenue}</td></tr>
<tr><td>ROAS</td><td>{roas} (target {target_roas})</td></tr>
<tr><td>Break-even ROAS</td><td>{be_roas}</td></tr>
<tr><td>Impressions</td><td>{impr}</td></tr>
<tr><td>Clicks</td><td>{clicks}</td></tr>
<tr><td>CTR</td><td>{ctr}</td></tr>
<tr><td>CPC</td><td>{cpc}</td></tr>
<tr><td>Conversions</td><td>{conv}</td></tr>
<tr><td>Conversion rate</td><td>{cr}</td></tr>
<tr><td>CPA</td><td>{cpa} (target {target_cpa})</td></tr></table>
<div class="verdict"><strong>Verdict: {verdict}</strong><br>{reason}</div>
<h2>Pacing</h2>
<p>Spent {spend} of a {budget} budget; {elapsed:.1f}% of the campaign period
has elapsed. Projected spend: {projected} ({pace_status}).</p>
<h2>Weekly revenue</h2>
{bars}
<h2>Weekly breakdown</h2>
<table><tr><th>Week</th><th>Spend</th><th>Impressions</th><th>Clicks</th>
<th>Conversions</th><th>Revenue</th><th>ROAS</th></tr>{week_rows}</table>
<p><em>Generated by Marketing Campaign Planner — free and open source.</em></p>
</body></html>
""".format(
        name=html.escape(campaign["name"]), channel=html.escape(campaign["channel"]),
        status=html.escape(campaign["status"]), start=campaign["start_date"],
        end=campaign["end_date"], goal=html.escape(campaign["goal"]),
        budget=format_money(campaign["budget_cents"]), as_of=as_of,
        spend=format_money(summary["spend_cents"]),
        revenue=format_money(summary["revenue_cents"]),
        roas=_fmt_roas(summary["roas"]),
        target_roas=("%.2fx" % campaign["target_roas"]) if campaign.get("target_roas") else "n/a",
        be_roas=("%.2fx" % summary["breakeven_roas"]) if summary["breakeven_roas"] else "n/a",
        impr=format(summary["impressions"], ","), clicks=format(summary["clicks"], ","),
        ctr=_fmt_pct(summary["ctr_pct"]), cpc=_fmt_money_or_na(summary["cpc_cents"]),
        conv=format(summary["conversions"], ","),
        cr=_fmt_pct(summary["conversion_rate_pct"]),
        cpa=_fmt_money_or_na(summary["cpa_cents"]),
        target_cpa=format_money(campaign["target_cpa_cents"]) if campaign.get("target_cpa_cents") else "n/a",
        verdict=summary["verdict"], reason=html.escape(summary["verdict_reason"]),
        elapsed=summary["pacing"]["elapsed_pct"],
        projected=format_money(summary["pacing"]["projected_spend_cents"]),
        pace_status=summary["pacing"]["status"], bars=bars, week_rows=week_rows,
    )


def export_csv(store):
    """All weekly results as CSV text."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["campaign", "channel", "week", "spend", "impressions",
                     "clicks", "conversions", "revenue"])
    for row in store.all_results():
        campaign = store.get_campaign(row["campaign_id"])
        writer.writerow([
            campaign["name"] if campaign else row["campaign_id"],
            campaign["channel"] if campaign else "",
            row["week"], "%.2f" % (row["spend_cents"] / 100),
            row["impressions"], row["clicks"], row["conversions"],
            "%.2f" % (row["revenue_cents"] / 100),
        ])
    return buffer.getvalue()


def export_json(store):
    """The whole store (campaigns + results) as indented JSON."""
    return json.dumps(store.data, indent=2, sort_keys=True) + "\n"
