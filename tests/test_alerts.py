import os
import tempfile
import unittest
from datetime import date

from campaign_planner.alerts import generate_alerts
from campaign_planner.demo import seed_store
from campaign_planner.store import Store


def seeded_store(test):
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    store = Store(os.path.join(tmp.name, "campaigns.json"))
    seed_store(store)
    return store


class TestAlerts(unittest.TestCase):
    def test_demo_alerts_include_roas_below_target(self):
        store = seeded_store(self)
        alerts = generate_alerts(store, date(2026, 11, 29))
        messages = " ".join(a["message"] for a in alerts)
        # Meta ROAS 2.40 < 2.50 target every week; LinkedIn 1.09 < 1.50 too.
        self.assertTrue(any("Meta Spring Sale" in a["campaign"] for a in alerts))
        self.assertIn("ROAS below", messages)

    def test_ending_soon_with_unspent_budget(self):
        store = seeded_store(self)
        # Email spent $250 of $300 — unspent $50, ends 2026-11-30.
        alerts = generate_alerts(store, date(2026, 11, 29))
        ending = [a for a in alerts if "Ends in" in a["message"]]
        self.assertTrue(any(a["campaign"] == "Email Welcome Series" for a in ending))

    def test_no_results_in_14_days(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(os.path.join(tmp.name, "c.json"))
        store.add_campaign(
            name="Silent Campaign", channel="Meta", status="live",
            start_date="2026-11-01", end_date="2026-12-31", budget_cents=100000,
            goal="sales", target_cpa_cents=1000, target_roas=2.0)
        store.log_result("silent-campaign", "2026-11-02", 10000, 1000, 50, 2, 20000)
        alerts = generate_alerts(store, date(2026, 11, 29))
        self.assertTrue(any("No results logged" in a["message"] for a in alerts))

    def test_overspend_alert(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(os.path.join(tmp.name, "c.json"))
        store.add_campaign(
            name="Spender", channel="Google Ads", status="live",
            start_date="2026-11-02", end_date="2026-11-30", budget_cents=100000,
            goal="sales", target_cpa_cents=1000, target_roas=2.0)
        store.log_result("spender", "2026-11-02", 90000, 1000, 500, 10, 100000)
        store.log_result("spender", "2026-11-09", 90000, 1000, 500, 10, 100000)
        alerts = generate_alerts(store, date(2026, 11, 16))
        self.assertTrue(any("Overspending" in a["message"] for a in alerts))

    def test_healthy_campaign_no_alerts(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(os.path.join(tmp.name, "c.json"))
        store.add_campaign(
            name="Healthy", channel="Email", status="live",
            start_date="2026-11-02", end_date="2026-11-30", budget_cents=100000,
            goal="sales", target_cpa_cents=1000, target_roas=2.0)
        for week in ("2026-11-02", "2026-11-09", "2026-11-16", "2026-11-23"):
            store.log_result("healthy", week, 10000, 10000, 500, 20, 50000)
        alerts = generate_alerts(store, date(2026, 11, 20))
        self.assertEqual(alerts, [])


if __name__ == "__main__":
    unittest.main()
