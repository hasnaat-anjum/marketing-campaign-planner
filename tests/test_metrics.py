import unittest
from datetime import date

from campaign_planner.metrics import (
    aggregate, breakeven_roas, conversion_rate, cpa_cents, cpc_cents, ctr,
    pacing, roas, verdict,
)

D = date


def camp(**over):
    base = {"target_roas": 3.0, "target_cpa_cents": 2500}
    base.update(over)
    return base


def totals(**over):
    base = {"weeks": 4, "clicks": 1000, "spend_cents": 100000,
            "revenue_cents": 300000, "cpa_cents": 2500.0, "roas": 3.0,
            "impressions": 50000, "conversions": 40}
    base.update(over)
    return base


class TestBasicMetrics(unittest.TestCase):
    def test_ctr(self):
        self.assertAlmostEqual(ctr(300, 10000), 3.0)

    def test_ctr_zero_impressions_is_none(self):
        self.assertIsNone(ctr(10, 0))

    def test_cpc(self):
        self.assertAlmostEqual(cpc_cents(50000, 1000), 50.0)

    def test_cpc_zero_clicks_is_none(self):
        self.assertIsNone(cpc_cents(50000, 0))

    def test_cpa(self):
        self.assertAlmostEqual(cpa_cents(100000, 40), 2500.0)

    def test_cpa_zero_conversions_is_none(self):
        self.assertIsNone(cpa_cents(100000, 0))

    def test_roas(self):
        self.assertAlmostEqual(roas(300000, 100000), 3.0)

    def test_roas_zero_spend_is_none(self):
        self.assertIsNone(roas(1000, 0))

    def test_conversion_rate(self):
        self.assertAlmostEqual(conversion_rate(40, 1000), 4.0)

    def test_conversion_rate_zero_clicks_is_none(self):
        self.assertIsNone(conversion_rate(5, 0))

    def test_aggregate_sums_and_metrics(self):
        rows = [
            {"spend_cents": 45000, "impressions": 22500, "clicks": 675,
             "conversions": 18, "revenue_cents": 144000, "week": "2026-11-02"},
            {"spend_cents": 45000, "impressions": 22500, "clicks": 675,
             "conversions": 18, "revenue_cents": 144000, "week": "2026-11-09"},
        ]
        out = aggregate(rows)
        self.assertEqual(out["spend_cents"], 90000)
        self.assertEqual(out["revenue_cents"], 288000)
        self.assertEqual(out["clicks"], 1350)
        self.assertEqual(out["weeks"], 2)
        self.assertAlmostEqual(out["roas"], 3.2)
        self.assertAlmostEqual(out["cpa_cents"], 2500.0)
        self.assertAlmostEqual(out["ctr_pct"], 3.0)

    def test_aggregate_empty(self):
        out = aggregate([])
        self.assertEqual(out["spend_cents"], 0)
        self.assertIsNone(out["roas"])
        self.assertIsNone(out["cpa_cents"])


class TestBreakeven(unittest.TestCase):
    def test_40_percent_margin(self):
        self.assertAlmostEqual(breakeven_roas(40.0), 2.5)

    def test_50_percent_margin(self):
        self.assertAlmostEqual(breakeven_roas(50.0), 2.0)

    def test_none_margin(self):
        self.assertIsNone(breakeven_roas(None))

    def test_zero_or_full_margin_is_none(self):
        self.assertIsNone(breakeven_roas(0))
        self.assertIsNone(breakeven_roas(100))
        self.assertIsNone(breakeven_roas(120))


class TestPacing(unittest.TestCase):
    def test_halfway_on_track(self):
        out = pacing(200000, 100000, D(2026, 11, 2), D(2026, 11, 30), D(2026, 11, 16))
        self.assertEqual(out["status"], "on track")
        self.assertAlmostEqual(out["projected_spend_cents"], 200000, delta=15000)

    def test_overspending(self):
        out = pacing(200000, 180000, D(2026, 11, 2), D(2026, 11, 30), D(2026, 11, 16))
        self.assertEqual(out["status"], "overspending")

    def test_underspending(self):
        out = pacing(200000, 20000, D(2026, 11, 2), D(2026, 11, 30), D(2026, 11, 16))
        self.assertEqual(out["status"], "underspending")

    def test_before_start(self):
        out = pacing(200000, 0, D(2026, 11, 2), D(2026, 11, 30), D(2026, 11, 1))
        self.assertEqual(out["elapsed_pct"], 0.0)

    def test_after_end(self):
        out = pacing(200000, 190000, D(2026, 11, 2), D(2026, 11, 30), D(2026, 12, 5))
        self.assertEqual(out["elapsed_pct"], 100.0)
        self.assertEqual(out["status"], "on track")


class TestVerdict(unittest.TestCase):
    def test_insufficient_data_keeps(self):
        v, r = verdict(totals(weeks=1, clicks=10), camp())
        self.assertEqual(v, "Keep")
        self.assertIn("Not enough data", r)

    def test_insufficient_clicks_keeps(self):
        v, _r = verdict(totals(weeks=4, clicks=19), camp())
        self.assertEqual(v, "Keep")

    def test_scale_when_roas_beats_target_by_20pct(self):
        v, _r = verdict(totals(roas=3.6, cpa_cents=2000.0), camp())
        self.assertEqual(v, "Scale")

    def test_keep_when_roas_meets_target(self):
        v, _r = verdict(totals(roas=3.0, cpa_cents=2500.0), camp())
        self.assertEqual(v, "Keep")

    def test_fix_when_roas_below_target(self):
        v, _r = verdict(totals(roas=2.4, cpa_cents=2000.0), camp())
        self.assertEqual(v, "Fix")

    def test_pause_when_both_roas_and_cpa_bad(self):
        v, _r = verdict(totals(roas=2.4, cpa_cents=3000.0), camp())
        self.assertEqual(v, "Pause")

    def test_pause_when_roas_under_70pct_of_target(self):
        v, _r = verdict(totals(roas=2.0, cpa_cents=2000.0), camp())
        self.assertEqual(v, "Pause")

    def test_fix_when_roas_ok_but_cpa_bad(self):
        v, _r = verdict(totals(roas=3.0, cpa_cents=3000.0), camp())
        self.assertEqual(v, "Fix")

    def test_cpa_only_pause(self):
        v, _r = verdict(totals(roas=None, cpa_cents=4000.0),
                        camp(target_roas=None))
        self.assertEqual(v, "Pause")

    def test_no_targets_high_roas_scales(self):
        v, _r = verdict(totals(roas=2.5), camp(target_roas=None, target_cpa_cents=None))
        self.assertEqual(v, "Scale")

    def test_pacing_warning_appended(self):
        t = totals(roas=3.0, cpa_cents=2500.0)
        t["pacing"] = {"projected_vs_budget": 1.35}
        _v, reason = verdict(t, camp())
        self.assertIn("overspending", reason)


if __name__ == "__main__":
    unittest.main()
