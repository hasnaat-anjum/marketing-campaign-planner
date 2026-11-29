import os
import tempfile
import unittest

from campaign_planner.importer import import_csv
from campaign_planner.store import Store


def make_store(test):
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    store = Store(os.path.join(tmp.name, "campaigns.json"))
    store.add_campaign(
        name="Google Search", channel="Google Ads", status="live",
        start_date="2026-11-02", end_date="2026-11-30", budget_cents=200000,
        goal="sales", target_cpa_cents=2500, target_roas=3.0)
    return store, tmp


def write_csv(tmp, text, name="import.csv"):
    path = os.path.join(tmp.name, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class TestCsvImport(unittest.TestCase):
    def test_basic_import(self):
        store, tmp = make_store(self)
        path = write_csv(tmp, "campaign,week,spend,impressions,clicks,conversions,revenue\n"
                              "Google Search,2026-11-02,450,22500,675,18,1440\n")
        result = import_csv(store, path)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["errors"], [])
        rows = store.results_for("google-search")
        self.assertEqual(rows[0]["spend_cents"], 45000)
        self.assertEqual(rows[0]["revenue_cents"], 144000)

    def test_alias_headers(self):
        store, tmp = make_store(self)
        path = write_csv(tmp, "campaign_name,date,cost,impr,clicks,conv,sales\n"
                              "Google Search,2026-11-09,450,22500,675,18,1440\n")
        result = import_csv(store, path)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["errors"], [])

    def test_bad_row_reported_good_row_imported(self):
        store, tmp = make_store(self)
        path = write_csv(tmp, "campaign,week,spend,impressions,clicks,conversions,revenue\n"
                              "Google Search,2026-11-02,450,22500,675,18,1440\n"
                              "Google Search,not-a-date,100,10,1,0,0\n"
                              "Ghost Campaign,2026-11-02,100,10,1,0,0\n"
                              "Google Search,2026-11-09,300,15000,400,10,900\n")
        result = import_csv(store, path)
        self.assertEqual(result["imported"], 2)
        self.assertEqual(len(result["errors"]), 2)
        self.assertTrue(any("not-a-date" in e or "week" in e for e in result["errors"]))
        self.assertTrue(any("Ghost Campaign" in e for e in result["errors"]))

    def test_missing_campaign_column(self):
        store, tmp = make_store(self)
        path = write_csv(tmp, "week,spend\n2026-11-02,100\n")
        result = import_csv(store, path)
        self.assertEqual(result["imported"], 0)
        self.assertTrue(result["errors"])

    def test_blank_lines_skipped(self):
        store, tmp = make_store(self)
        path = write_csv(tmp, "campaign,week,spend,impressions,clicks,conversions,revenue\n"
                              "Google Search,2026-11-02,450,22500,675,18,1440\n\n")
        result = import_csv(store, path)
        self.assertEqual(result["imported"], 1)

    def test_negative_spend_is_an_error(self):
        store, tmp = make_store(self)
        path = write_csv(tmp, "campaign,week,spend,impressions,clicks,conversions,revenue\n"
                              "Google Search,2026-11-02,-50,100,10,1,0\n")
        result = import_csv(store, path)
        self.assertEqual(result["imported"], 0)
        self.assertEqual(len(result["errors"]), 1)


if __name__ == "__main__":
    unittest.main()
