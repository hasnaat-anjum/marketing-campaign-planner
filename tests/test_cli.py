"""End-to-end CLI tests: run the real CLI in-process with argv and check
its output and the store it leaves behind."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from campaign_planner.cli import main


def run_cli(test, argv, store_path):
    full = ["--store", store_path] + argv
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(full)
    return code, out.getvalue(), err.getvalue()


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = os.path.join(self.tmp.name, "campaigns.json")

    def test_seed_then_dashboard(self):
        code, out, _err = run_cli(self, ["seed"], self.store)
        self.assertEqual(code, 0)
        self.assertIn("Seeded 6 campaigns", out)
        code, out, _err = run_cli(self, ["dashboard", "--as-of", "2026-11-29"], self.store)
        self.assertEqual(code, 0)
        self.assertIn("$5,600.00", out)
        self.assertIn("$16,300.00", out)

    def test_add_list_show_update_delete(self):
        code, out, _ = run_cli(self, [
            "campaign", "add", "My Launch", "--channel", "Meta",
            "--start", "2026-11-02", "--end", "2026-11-30",
            "--budget", "500", "--goal", "leads",
            "--target-cpa", "10", "--target-roas", "2.5"], self.store)
        self.assertEqual(code, 0)
        self.assertIn("my-launch", out)
        code, out, _ = run_cli(self, ["campaign", "list"], self.store)
        self.assertIn("My Launch", out)
        code, out, _ = run_cli(self, ["campaign", "show", "my-launch"], self.store)
        self.assertIn("My Launch", out)
        code, out, _ = run_cli(self, ["campaign", "update", "my-launch", "--status", "paused"], self.store)
        self.assertEqual(code, 0)
        code, out, _ = run_cli(self, ["campaign", "delete", "my-launch"], self.store)
        self.assertEqual(code, 0)
        code, out, _ = run_cli(self, ["campaign", "list"], self.store)
        self.assertIn("No campaigns", out)

    def test_add_validation_error(self):
        code, _out, err = run_cli(self, [
            "campaign", "add", "Bad Dates", "--channel", "Meta",
            "--start", "2026-11-30", "--end", "2026-11-02",
            "--budget", "500"], self.store)
        self.assertEqual(code, 1)
        self.assertIn("end_date", err)

    def test_log_and_report(self):
        run_cli(self, ["seed"], self.store)
        code, out, _ = run_cli(self, [
            "log", "google-brand-search", "--week", "2026-11-30",
            "--spend", "50", "--impressions", "6000", "--clicks", "250",
            "--conversions", "5", "--revenue", "400"], self.store)
        self.assertEqual(code, 0)
        code, out, _ = run_cli(self, [
            "report", "google-brand-search", "--as-of", "2026-11-30"], self.store)
        self.assertEqual(code, 0)
        self.assertIn("$450.00", out)  # $400 original + $50 new week

    def test_import_csv_via_cli(self):
        run_cli(self, ["seed"], self.store)
        csv_path = os.path.join(self.tmp.name, "extra.csv")
        with open(csv_path, "w") as handle:
            handle.write("campaign,week,spend,impressions,clicks,conversions,revenue\n"
                         "Meta Spring Sale,2026-11-30,100,10000,300,5,250\n")
        code, out, _ = run_cli(self, ["import-csv", csv_path], self.store)
        self.assertEqual(code, 0)
        self.assertIn("Imported 1 row", out)

    def test_reallocate_via_cli(self):
        run_cli(self, ["seed"], self.store)
        code, out, _ = run_cli(self, ["reallocate", "--budget", "6300"], self.store)
        self.assertEqual(code, 0)
        self.assertIn("$875.00", out)
        self.assertIn("Projected extra revenue: $4,622.73", out)

    def test_utm_via_cli(self):
        code, out, _ = run_cli(self, [
            "utm", "https://example.com/shoes", "--source", "google",
            "--medium", "cpc", "--campaign", "Spring Sale"], self.store)
        self.assertEqual(code, 0)
        self.assertIn("utm_campaign=spring-sale", out)

    def test_alerts_via_cli(self):
        run_cli(self, ["seed"], self.store)
        code, out, _ = run_cli(self, ["alerts", "--as-of", "2026-11-29"], self.store)
        self.assertEqual(code, 0)
        self.assertIn("ROAS below", out)

    def test_export_via_cli(self):
        run_cli(self, ["seed"], self.store)
        code, out, _ = run_cli(self, ["export", "--format", "json"], self.store)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data["campaigns"]), 6)

    def test_module_runs_as_script(self):
        result = subprocess.run(
            [sys.executable, "-m", "campaign_planner", "--store", self.store,
             "seed"],
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Seeded 6 campaigns", result.stdout)


if __name__ == "__main__":
    unittest.main()
