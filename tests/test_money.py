import unittest
from decimal import Decimal

from campaign_planner.money import (
    cents_to_dollars, dollars_to_cents, format_money, format_money_short,
)


class TestMoney(unittest.TestCase):
    def test_string_dollars(self):
        self.assertEqual(dollars_to_cents("1200"), 120000)

    def test_string_with_decimals(self):
        self.assertEqual(dollars_to_cents("19.99"), 1999)

    def test_dollar_sign_and_commas(self):
        self.assertEqual(dollars_to_cents("$1,234.56"), 123456)

    def test_float_input_no_drift(self):
        # 19.99 as a float is 19.989999...; parsing must still give 1999.
        self.assertEqual(dollars_to_cents(19.99), 1999)
        self.assertEqual(dollars_to_cents(0.1) + dollars_to_cents(0.2), 30)

    def test_int_input_is_dollars(self):
        self.assertEqual(dollars_to_cents(5), 500)

    def test_decimal_input(self):
        self.assertEqual(dollars_to_cents(Decimal("2.50")), 250)

    def test_half_cent_rounds_up(self):
        self.assertEqual(dollars_to_cents("10.005"), 1001)

    def test_invalid_raises(self):
        for bad in ("", "abc", "$", None, [1]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                dollars_to_cents(bad)

    def test_cents_to_dollars(self):
        self.assertEqual(cents_to_dollars(1999), Decimal("19.99"))

    def test_format_money(self):
        self.assertEqual(format_money(123456), "$1,234.56")
        self.assertEqual(format_money(0), "$0.00")
        self.assertEqual(format_money(-2500), "-$25.00")

    def test_format_money_short(self):
        self.assertEqual(format_money_short(50000), "$500.00")
        self.assertEqual(format_money_short(123456789), "$1,234.6k")


if __name__ == "__main__":
    unittest.main()
