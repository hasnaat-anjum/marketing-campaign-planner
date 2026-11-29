import os
import tempfile
import unittest
from datetime import date

from campaign_planner.demo import seed_store
from campaign_planner.reallocate import plan_reallocation
from campaign_planner.store import Store


def seeded_store(test):
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    store = Store(os.path.join(tmp.name, "campaigns.json"))
    seed_store(store)
    return store


class TestReallocate(unittest.TestCase):
    def test_demo_plan_moves_money_to_top_performers(self):
        store = seeded_store(self)
        plan = plan_reallocation(store, 630000)
        # Donors (25% of budget each): Meta $375 + TikTok $200 + LinkedIn $300
        self.assertEqual(plan["pool_cents"], 87500)
        donor_names = {d["campaign"] for d in plan["donors"]}
        self.assertEqual(donor_names, {"Meta Spring Sale", "TikTok Viral Launch", "LinkedIn B2B Leads"})
        receiver_names = {r["campaign"] for r in plan["receivers"]}
        self.assertEqual(receiver_names, {"Email Welcome Series", "Google Brand Search"})
        # Receiver shares sum exactly to the pool.
        self.assertEqual(sum(r["amount_cents"] for r in plan["receivers"]), 87500)
        # Brand Search (ROAS 8) gets more than Email (ROAS 6).
        amounts = {r["campaign"]: r["amount_cents"] for r in plan["receivers"]}
        self.assertEqual(amounts["Email Welcome Series"], 37500)
        self.assertEqual(amounts["Google Brand Search"], 50000)
        # Projected extra revenue, hand-checked:
        # gained 375*6.00 + 500*8.00 = $6,250.00; lost 375*2.40 + 300*1.09
        # + 200*2.00 = $1,627.27; net $4,622.73.
        self.assertEqual(plan["projected_extra_revenue_cents"], 462273)

    def test_insufficient_data_never_donates(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(os.path.join(tmp.name, "c.json"))
        store.add_campaign(
            name="New Bad Campaign", channel="Meta", status="live",
            start_date="2026-11-02", end_date="2026-11-30", budget_cents=100000,
            goal="sales", target_cpa_cents=1000, target_roas=5.0)
        # One week, 5 clicks, terrible ROAS — still must not donate.
        store.log_result("new-bad-campaign", "2026-11-02", 50000, 1000, 5, 0, 0)
        plan = plan_reallocation(store, 100000)
        self.assertEqual(plan["pool_cents"], 0)
        self.assertEqual(len(plan["donors"]), 0)
        self.assertTrue(any("too little data" in s["reason"] for s in plan["skipped"]))

    def test_no_donors_note(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(os.path.join(tmp.name, "c.json"))
        store.add_campaign(
            name="Good One", channel="Meta", status="live",
            start_date="2026-11-02", end_date="2026-11-30", budget_cents=100000,
            goal="sales", target_cpa_cents=1000, target_roas=2.0)
        for week in ("2026-11-02", "2026-11-09"):
            store.log_result("good-one", week, 10000, 10000, 500, 20, 50000)
        plan = plan_reallocation(store, 100000)
        self.assertEqual(plan["pool_cents"], 0)
        self.assertIn("No underperforming", plan["note"])

    def test_no_receivers_note(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(os.path.join(tmp.name, "c.json"))
        store.add_campaign(
            name="Bad One", channel="Meta", status="live",
            start_date="2026-11-02", end_date="2026-11-30", budget_cents=100000,
            goal="sales", target_cpa_cents=1000, target_roas=5.0)
        for week in ("2026-11-02", "2026-11-09"):
            store.log_result("bad-one", week, 50000, 10000, 500, 5, 10000)
        plan = plan_reallocation(store, 100000)
        self.assertEqual(plan["pool_cents"], 0)
        self.assertIn("No top-performing", plan["note"])


if __name__ == "__main__":
    unittest.main()
