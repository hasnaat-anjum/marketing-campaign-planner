import json
import os
import tempfile
import unittest

from campaign_planner.store import Store


def make_store(test):
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    return Store(os.path.join(tmp.name, "campaigns.json"))


def add_campaign(store, name="Test Campaign", **over):
    fields = {
        "name": name, "channel": "Google Ads", "status": "live",
        "start_date": "2026-11-02", "end_date": "2026-11-30",
        "budget_cents": 200000, "goal": "sales",
        "target_cpa_cents": 2500, "target_roas": 3.0,
    }
    fields.update(over)
    return store.add_campaign(**fields)


class TestStoreCampaigns(unittest.TestCase):
    def test_add_and_get_by_id_and_name(self):
        store = make_store(self)
        c = add_campaign(store)
        self.assertEqual(c["id"], "test-campaign")
        self.assertIsNotNone(store.get_campaign("test-campaign"))
        self.assertIsNotNone(store.get_campaign("Test Campaign"))
        self.assertIsNotNone(store.get_campaign("test campaign"))

    def test_duplicate_name_gets_unique_id(self):
        store = make_store(self)
        add_campaign(store)
        second = add_campaign(store)
        self.assertEqual(second["id"], "test-campaign-2")

    def test_end_before_start_rejected(self):
        store = make_store(self)
        with self.assertRaises(ValueError):
            add_campaign(store, start_date="2026-11-30", end_date="2026-11-02")

    def test_zero_budget_rejected(self):
        store = make_store(self)
        with self.assertRaises(ValueError):
            add_campaign(store, budget_cents=0)

    def test_unknown_channel_rejected(self):
        store = make_store(self)
        with self.assertRaises(ValueError):
            add_campaign(store, channel="Carrier Pigeon")

    def test_unknown_status_rejected(self):
        store = make_store(self)
        with self.assertRaises(ValueError):
            add_campaign(store, status="flying")

    def test_update(self):
        store = make_store(self)
        add_campaign(store)
        updated = store.update_campaign("test-campaign", status="paused")
        self.assertEqual(updated["status"], "paused")
        self.assertEqual(updated["name"], "Test Campaign")

    def test_update_unknown_raises(self):
        store = make_store(self)
        with self.assertRaises(ValueError):
            store.update_campaign("nope", status="paused")

    def test_delete_removes_campaign_and_results(self):
        store = make_store(self)
        c = add_campaign(store)
        store.log_result(c["id"], "2026-11-02", 10000, 100, 10, 1, 20000)
        store.delete_campaign(c["id"])
        self.assertEqual(store.list_campaigns(), [])
        self.assertEqual(store.all_results(), [])

    def test_list_filters(self):
        store = make_store(self)
        add_campaign(store, name="A", channel="Meta")
        add_campaign(store, name="B", channel="Google Ads", status="paused")
        self.assertEqual(len(store.list_campaigns(channel="Meta")), 1)
        self.assertEqual(len(store.list_campaigns(status="paused")), 1)


class TestStoreResults(unittest.TestCase):
    def test_log_and_round_trip(self):
        store = make_store(self)
        c = add_campaign(store)
        store.log_result(c["id"], "2026-11-02", 45000, 22500, 675, 18, 144000)
        rows = store.results_for(c["id"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["spend_cents"], 45000)
        # Reload from disk: data survives.
        store2 = Store(store.path)
        self.assertEqual(len(store2.results_for(c["id"])), 1)

    def test_logging_same_week_accumulates(self):
        store = make_store(self)
        c = add_campaign(store)
        store.log_result(c["id"], "2026-11-02", 10000, 100, 10, 1, 20000)
        store.log_result(c["id"], "2026-11-02", 5000, 50, 5, 1, 10000)
        rows = store.results_for(c["id"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["spend_cents"], 15000)
        self.assertEqual(rows[0]["clicks"], 15)

    def test_negative_value_rejected(self):
        store = make_store(self)
        c = add_campaign(store)
        with self.assertRaises(ValueError):
            store.log_result(c["id"], "2026-11-02", -100, 0, 0, 0, 0)

    def test_unknown_campaign_rejected(self):
        store = make_store(self)
        with self.assertRaises(ValueError):
            store.log_result("ghost", "2026-11-02", 100, 0, 0, 0, 0)

    def test_backup_created_and_recovery(self):
        store = make_store(self)
        c = add_campaign(store)
        store.log_result(c["id"], "2026-11-02", 10000, 100, 10, 1, 20000)
        self.assertTrue(os.path.exists(store.path + ".bak"))
        # Corrupt the main file, recover from backup.
        with open(store.path, "w") as handle:
            handle.write("{not json")
        store2 = Store.__new__(Store)
        store2.path = store.path
        self.assertTrue(store2.recover_from_backup())
        self.assertEqual(len(store2.list_campaigns()), 1)

    def test_recovery_without_backup_fails(self):
        store = make_store(self)
        self.assertFalse(store.recover_from_backup())

    def test_last_result_week(self):
        store = make_store(self)
        c = add_campaign(store)
        self.assertIsNone(store.last_result_week(c["id"]))
        store.log_result(c["id"], "2026-11-09", 100, 0, 0, 0, 0)
        store.log_result(c["id"], "2026-11-02", 100, 0, 0, 0, 0)
        self.assertEqual(str(store.last_result_week(c["id"])), "2026-11-09")


if __name__ == "__main__":
    unittest.main()
