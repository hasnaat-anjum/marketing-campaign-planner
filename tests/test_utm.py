import os
import tempfile
import unittest

from campaign_planner.store import Store
from campaign_planner.utm import build_utm_url, normalise_campaign_name


class TestUtm(unittest.TestCase):
    def test_basic_link(self):
        url = build_utm_url("https://example.com/shoes", "google", "cpc", "Spring Sale")
        self.assertEqual(
            url, "https://example.com/shoes?utm_source=google&utm_medium=cpc&utm_campaign=spring-sale")

    def test_term_and_content(self):
        url = build_utm_url("https://example.com", "meta", "social", "Launch",
                            term="sneakers", content="video-ad")
        self.assertIn("utm_term=sneakers", url)
        self.assertIn("utm_content=video-ad", url)

    def test_existing_query_preserved(self):
        url = build_utm_url("https://example.com/?ref=home", "google", "cpc", "Sale")
        self.assertIn("ref=home", url)
        self.assertIn("utm_source=google", url)

    def test_normalise_campaign_name(self):
        self.assertEqual(normalise_campaign_name("Spring Sale 2026!"), "spring-sale-2026")
        self.assertEqual(normalise_campaign_name("  BIG   Launch "), "big-launch")

    def test_bad_base_url_rejected(self):
        for bad in ("", "example.com", "ftp://example.com", "http://"):
            with self.assertRaises(ValueError, msg=bad):
                build_utm_url(bad, "google", "cpc", "Sale")

    def test_missing_field_rejected(self):
        with self.assertRaises(ValueError):
            build_utm_url("https://example.com", "", "cpc", "Sale")
        with self.assertRaises(ValueError):
            build_utm_url("https://example.com", "google", "cpc", "")

    def test_url_with_path(self):
        url = build_utm_url("https://shop.example.com/products/shoes", "tiktok", "video", "Viral")
        self.assertTrue(url.startswith("https://shop.example.com/products/shoes?"))


if __name__ == "__main__":
    unittest.main()
