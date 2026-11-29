"""Persistence: an atomic JSON store with a .bak backup.

The store file holds ``{"version": 1, "campaigns": [...], "results": [...]}``.
Saves write to a temporary file in the same directory and then
``os.replace`` it over the real file, so a crash mid-save can never leave a
half-written store. Before replacing, the previous store is copied to
``<path>.bak``; if the main file is ever corrupt, the store can be
recovered from that backup with :func:`recover_from_backup`.
"""

import json
import os
import re
import shutil
from datetime import date

CHANNELS = ["Google Ads", "Meta", "TikTok", "LinkedIn", "Email", "SEO", "Other"]
STATUSES = ["planning", "live", "paused", "completed"]
GOALS = ["leads", "sales", "traffic", "awareness"]
STORE_VERSION = 1


def slugify(name):
    """Lowercase, hyphens for spaces, keep letters/digits/hyphens only."""
    text = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    text = re.sub(r"-+", "-", text)
    return text or "campaign"


def parse_date(text, field="date"):
    """Parse a YYYY-MM-DD date, raising a clear ValueError otherwise."""
    try:
        return date.fromisoformat(str(text).strip())
    except (ValueError, AttributeError):
        raise ValueError("%s must be a YYYY-MM-DD date, got %r" % (field, text))


def validate_campaign(data, partial=False):
    """Validate campaign fields. ``partial`` allows a subset (for updates)."""
    if not partial or "name" in data:
        if not str(data.get("name", "")).strip():
            raise ValueError("campaign name is required")
    if not partial or "channel" in data:
        if data.get("channel") not in CHANNELS:
            raise ValueError(
                "channel must be one of: %s" % ", ".join(CHANNELS)
            )
    if not partial or "status" in data:
        if data.get("status") not in STATUSES:
            raise ValueError(
                "status must be one of: %s" % ", ".join(STATUSES)
            )
    if not partial or "goal" in data:
        if data.get("goal") not in GOALS:
            raise ValueError("goal must be one of: %s" % ", ".join(GOALS))
    start = end = None
    if "start_date" in data:
        start = parse_date(data["start_date"], "start_date")
    if "end_date" in data:
        end = parse_date(data["end_date"], "end_date")
    if start and end and end < start:
        raise ValueError("end_date %s is before start_date %s" % (end, start))
    if "budget_cents" in data and int(data["budget_cents"]) <= 0:
        raise ValueError("budget must be greater than $0")
    if "target_cpa_cents" in data and data["target_cpa_cents"] is not None and int(data["target_cpa_cents"]) <= 0:
        raise ValueError("target CPA must be greater than $0")
    if "target_roas" in data and data["target_roas"] is not None and float(data["target_roas"]) <= 0:
        raise ValueError("target ROAS must be greater than 0")
    if "gross_margin_pct" in data and data["gross_margin_pct"] is not None:
        margin = float(data["gross_margin_pct"])
        if margin <= 0 or margin > 100:
            raise ValueError("gross margin must be between 0 and 100")


class Store:
    """A JSON file holding campaigns and their weekly results."""

    def __init__(self, path):
        self.path = str(path)
        self.data = {"version": STORE_VERSION, "campaigns": [], "results": []}
        if os.path.exists(self.path):
            self.load()

    # -- loading / saving -------------------------------------------------
    def load(self):
        with open(self.path, "r", encoding="utf-8") as handle:
            self.data = json.load(handle)
        if not isinstance(self.data, dict) or "campaigns" not in self.data:
            raise ValueError("store file %s is not a campaign store" % self.path)
        self.data.setdefault("results", [])
        self.data.setdefault("version", STORE_VERSION)

    def save(self):
        """Atomic save: write temp file, back up the old store, replace."""
        directory = os.path.dirname(os.path.abspath(self.path)) or "."
        os.makedirs(directory, exist_ok=True)
        tmp_path = self.path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(self.data, handle, indent=2, sort_keys=True)
            handle.write("\n")
        if os.path.exists(self.path):
            shutil.copyfile(self.path, self.path + ".bak")
        os.replace(tmp_path, self.path)

    def recover_from_backup(self):
        """Restore the store from its .bak file. Returns True on success."""
        backup = self.path + ".bak"
        if not os.path.exists(backup):
            return False
        shutil.copyfile(backup, self.path)
        self.load()
        return True

    # -- campaigns ---------------------------------------------------------
    def _unique_id(self, name):
        base = slugify(name)
        candidate, n = base, 2
        taken = {c["id"] for c in self.data["campaigns"]}
        while candidate in taken:
            candidate = "%s-%d" % (base, n)
            n += 1
        return candidate

    def add_campaign(self, **fields):
        validate_campaign(fields)
        campaign = {
            "id": self._unique_id(fields["name"]),
            "name": fields["name"].strip(),
            "channel": fields["channel"],
            "status": fields["status"],
            "start_date": str(fields["start_date"]),
            "end_date": str(fields["end_date"]),
            "budget_cents": int(fields["budget_cents"]),
            "goal": fields["goal"],
            "target_cpa_cents": fields.get("target_cpa_cents"),
            "target_roas": fields.get("target_roas"),
            "gross_margin_pct": fields.get("gross_margin_pct"),
            "avg_order_value_cents": fields.get("avg_order_value_cents"),
        }
        self.data["campaigns"].append(campaign)
        self.save()
        return campaign

    def get_campaign(self, identifier):
        """Find a campaign by id or by (case-insensitive) name."""
        needle = str(identifier).strip().lower()
        for campaign in self.data["campaigns"]:
            if campaign["id"] == needle or campaign["name"].lower() == needle:
                return campaign
        return None

    def list_campaigns(self, channel=None, status=None):
        out = list(self.data["campaigns"])
        if channel:
            out = [c for c in out if c["channel"] == channel]
        if status:
            out = [c for c in out if c["status"] == status]
        return out

    def update_campaign(self, identifier, **fields):
        campaign = self.get_campaign(identifier)
        if campaign is None:
            raise ValueError("no campaign named %r" % identifier)
        merged = dict(campaign)
        merged.update({k: v for k, v in fields.items() if v is not None})
        validate_campaign(merged)
        campaign.update({k: v for k, v in fields.items() if v is not None})
        self.save()
        return campaign

    def delete_campaign(self, identifier):
        campaign = self.get_campaign(identifier)
        if campaign is None:
            raise ValueError("no campaign named %r" % identifier)
        self.data["campaigns"] = [
            c for c in self.data["campaigns"] if c["id"] != campaign["id"]
        ]
        self.data["results"] = [
            r for r in self.data["results"] if r["campaign_id"] != campaign["id"]
        ]
        self.save()
        return campaign

    # -- weekly results ----------------------------------------------------
    def log_result(self, campaign_id, week, spend_cents, impressions,
                   clicks, conversions, revenue_cents):
        """Log one week of results. Logging the same week twice adds to it
        (a second platform export for the same week accumulates)."""
        campaign = self.get_campaign(campaign_id)
        if campaign is None:
            raise ValueError("no campaign named %r" % campaign_id)
        week_date = parse_date(week, "week")
        for field, value in (
            ("spend", spend_cents), ("impressions", impressions),
            ("clicks", clicks), ("conversions", conversions),
            ("revenue", revenue_cents),
        ):
            if int(value) < 0:
                raise ValueError("%s cannot be negative" % field)
        week_key = week_date.isoformat()
        for row in self.data["results"]:
            if row["campaign_id"] == campaign["id"] and row["week"] == week_key:
                row["spend_cents"] += int(spend_cents)
                row["impressions"] += int(impressions)
                row["clicks"] += int(clicks)
                row["conversions"] += int(conversions)
                row["revenue_cents"] += int(revenue_cents)
                self.save()
                return row
        row = {
            "campaign_id": campaign["id"],
            "week": week_key,
            "spend_cents": int(spend_cents),
            "impressions": int(impressions),
            "clicks": int(clicks),
            "conversions": int(conversions),
            "revenue_cents": int(revenue_cents),
        }
        self.data["results"].append(row)
        self.save()
        return row

    def results_for(self, campaign_id):
        campaign = self.get_campaign(campaign_id)
        if campaign is None:
            raise ValueError("no campaign named %r" % campaign_id)
        return sorted(
            [r for r in self.data["results"] if r["campaign_id"] == campaign["id"]],
            key=lambda r: r["week"],
        )

    def all_results(self):
        return sorted(self.data["results"], key=lambda r: (r["campaign_id"], r["week"]))

    def last_result_week(self, campaign_id):
        rows = self.results_for(campaign_id)
        if not rows:
            return None
        return date.fromisoformat(rows[-1]["week"])
