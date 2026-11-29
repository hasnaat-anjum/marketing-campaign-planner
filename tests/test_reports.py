import json
import os
import tempfile
import unittest
from datetime import date

from campaign_planner.demo import seed_store
from campaign_planner.metrics import aggregate
from campaign_planner.reports import (
    campaign_report_html, campaign_report_markdown, campaign_summary,
    dashboard_text, export_csv, export_json,
)
from campaign_planner.store import Store


def seeded_store(test):
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    store = Store(os.path.join(tmp.name, "campaigns.json"))
    seed_store(store)
    return store


class TestReports(unittest.TestCase):
    def test_dashboard_totals_are_real(self):
        store = seeded_store(self)
        text = dashboard_text(store, date(2026, 11, 29))
        self.assertIn("$5,600.00", text)   # total spend
        self.assertIn("$16,300.00", text)  # total revenue
        self.assertIn("2.91x", text)       # blended ROAS
        self.assertIn("Google Ads", text)
        self.assertIn("ALERTS", text)

    def test_campaign_summary_demo_numbers(self):
        store = seeded_store(self)
        campaign = store.get_campaign("Google Search — Sneakers")
        summary = campaign_summary(store, campaign, date(2026, 11, 29))
        self.assertEqual(summary["spend_cents"], 180000)
        self.assertEqual(summary["revenue_cents"], 576000)
        self.assertAlmostEqual(summary["roas"], 3.2)
        self.assertAlmostEqual(summary["cpa_cents"], 2500.0)
        self.assertEqual(summary["verdict"], "Keep")
        self.assertAlmostEqual(summary["breakeven_roas"], 2.5)

    def test_worst_campaign_numbers(self):
        store = seeded_store(self)
        campaign = store.get_campaign("LinkedIn B2B Leads")
        summary = campaign_summary(store, campaign, date(2026, 11, 29))
        self.assertEqual(summary["spend_cents"], 110000)
        self.assertEqual(summary["revenue_cents"], 120000)
        self.assertAlmostEqual(summary["roas"], 120000 / 110000)
        self.assertEqual(summary["verdict"], "Pause")

    def test_best_campaign_numbers(self):
        store = seeded_store(self)
        campaign = store.get_campaign("Google Brand Search")
        summary = campaign_summary(store, campaign, date(2026, 11, 29))
        self.assertAlmostEqual(summary["roas"], 8.0)
        self.assertEqual(summary["verdict"], "Scale")

    def test_markdown_report_has_real_numbers(self):
        store = seeded_store(self)
        campaign = store.get_campaign("Meta Spring Sale")
        text = campaign_report_markdown(store, campaign, date(2026, 11, 29))
        self.assertIn("$1,350.00", text)
        self.assertIn("$3,240.00", text)
        self.assertIn("2.40x", text)
        self.assertIn("Pause", text)
        self.assertIn("2026-11-02", text)

    def test_html_report_self_contained(self):
        store = seeded_store(self)
        campaign = store.get_campaign("Email Welcome Series")
        text = campaign_report_html(store, campaign, date(2026, 11, 29))
        self.assertIn("<!DOCTYPE html>", text)
        self.assertIn("6.00x", text)
        self.assertIn("<svg", text)
        self.assertNotIn("<script", text.lower())

    def test_export_csv_and_json(self):
        store = seeded_store(self)
        csv_text = export_csv(store)
        self.assertIn("Google Search", csv_text)
        self.assertEqual(len(csv_text.strip().splitlines()), 25)  # header + 24 rows
        data = json.loads(export_json(store))
        self.assertEqual(len(data["campaigns"]), 6)
        self.assertEqual(len(data["results"]), 24)

    def test_empty_store_dashboard(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(os.path.join(tmp.name, "c.json"))
        self.assertIn("No campaigns yet", dashboard_text(store, date(2026, 11, 29)))


if __name__ == "__main__":
    unittest.main()
