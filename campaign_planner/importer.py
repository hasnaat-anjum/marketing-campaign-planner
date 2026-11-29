"""CSV import of weekly results (e.g. an ad-platform export).

Header aliases are matched case-insensitively, so exports from different
platforms work without renaming columns:

- campaign: campaign, campaign_name, campaign_id
- week: week, week_start, date
- spend: spend, cost, amount_spent
- impressions: impressions, impr, views
- clicks: clicks
- conversions: conversions, conversion, conv, leads
- revenue: revenue, income, sales

Bad rows never stop the import: each one is reported with its row number
and reason, and every good row is imported.
"""

import csv

from .money import dollars_to_cents
from .store import parse_date

HEADER_ALIASES = {
    "campaign": ["campaign", "campaign_name", "campaign_id", "ad_campaign"],
    "week": ["week", "week_start", "date", "day"],
    "spend": ["spend", "cost", "amount_spent", "spent"],
    "impressions": ["impressions", "impr", "views", "impression"],
    "clicks": ["clicks", "click"],
    "conversions": ["conversions", "conversion", "conv", "leads", "orders"],
    "revenue": ["revenue", "income", "sales", "purchase_value"],
}


def _map_headers(fieldnames):
    """Map the file's header names to our field names (or None)."""
    mapping = {}
    lowered = {str(h).strip().lower(): h for h in (fieldnames or [])}
    for field, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                mapping[field] = lowered[alias]
                break
    return mapping


def _parse_int(raw, field, row_no):
    try:
        value = int(str(raw).strip().replace(",", ""))
    except (ValueError, AttributeError):
        raise ValueError("row %d: %s %r is not a whole number" % (row_no, field, raw))
    if value < 0:
        raise ValueError("row %d: %s cannot be negative" % (row_no, field))
    return value


def import_csv(store, path):
    """Import weekly results from a CSV file.

    Returns ``{"imported": n, "errors": [str, ...]}``.
    """
    imported = 0
    errors = []
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return {"imported": 0, "errors": ["file has no header row"]}
        mapping = _map_headers(reader.fieldnames)
        missing = [f for f in ("campaign", "week") if f not in mapping]
        if missing:
            return {
                "imported": 0,
                "errors": ["missing required column(s): %s" % ", ".join(missing)],
            }
        for row_no, row in enumerate(reader, start=2):
            try:
                if row is None or all(
                    v is None or str(v).strip() == "" for v in row.values()
                ):
                    continue  # skip blank lines
                campaign_ref = str(row[mapping["campaign"]]).strip()
                if not campaign_ref:
                    raise ValueError("row %d: campaign is empty" % row_no)
                campaign = store.get_campaign(campaign_ref)
                if campaign is None:
                    raise ValueError(
                        "row %d: unknown campaign %r" % (row_no, campaign_ref)
                    )
                week = parse_date(row[mapping["week"]], "week").isoformat()
                spend = (
                    dollars_to_cents(row[mapping["spend"]])
                    if "spend" in mapping and str(row[mapping["spend"]]).strip() != ""
                    else 0
                )
                revenue = (
                    dollars_to_cents(row[mapping["revenue"]])
                    if "revenue" in mapping and str(row[mapping["revenue"]]).strip() != ""
                    else 0
                )
                impressions = (
                    _parse_int(row[mapping["impressions"]], "impressions", row_no)
                    if "impressions" in mapping and str(row[mapping["impressions"]]).strip() != ""
                    else 0
                )
                clicks = (
                    _parse_int(row[mapping["clicks"]], "clicks", row_no)
                    if "clicks" in mapping and str(row[mapping["clicks"]]).strip() != ""
                    else 0
                )
                conversions = (
                    _parse_int(row[mapping["conversions"]], "conversions", row_no)
                    if "conversions" in mapping and str(row[mapping["conversions"]]).strip() != ""
                    else 0
                )
                store.log_result(
                    campaign["id"], week, spend, impressions, clicks,
                    conversions, revenue,
                )
                imported += 1
            except (ValueError, KeyError) as exc:
                errors.append(str(exc))
    return {"imported": imported, "errors": errors}
