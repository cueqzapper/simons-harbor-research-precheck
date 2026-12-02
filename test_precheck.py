import contextlib
import io
import json
import tempfile
import unittest

import precheck

GOOD = {
    "summary": "240 buyers could pay USD 60 a month, serving one costs USD 20, first cash after 90 days. " * 2,
    "competition": "Two published tools cost between 60 and 145 a month.",
    "risks": "No interviews.",
    "customers": 240, "wtp_usd_month": 60, "cost_usd_month": 20, "days_to_cash": 90,
    "sources": [{"url": "https://example.com/a", "title": "a"}, {"url": "https://example.org/b", "title": "b"}],
}


def errors(record):
    return [m for level, m in precheck.check(record) if level == "error"]


class PrecheckTest(unittest.TestCase):
    def test_good_record_is_clean(self):
        self.assertEqual(precheck.check(GOOD), [])

    def test_factor_ten_between_field_and_text_is_a_hint(self):
        findings = precheck.check(dict(GOOD, customers=2400))
        self.assertTrue(any(level == "warn" and "factor 10" in m for level, m in findings))
        self.assertEqual(errors(dict(GOOD, customers=2400)), [])

    def test_unrelated_number_never_blocks(self):
        record = dict(GOOD, days_to_cash=60, cost_usd_month=6,
                      summary="240 buyers pay 60 a month, cost 6 each; " * 4)
        self.assertEqual(errors(record), [])

    def test_known_limit_same_number_elsewhere_hides_a_mistake(self):
        record = dict(GOOD, customers=430, summary=GOOD["summary"].replace("240", "43") + " setup 430")
        self.assertFalse(any("customers" in m for _, m in precheck.check(record)))

    def test_links_need_a_host(self):
        for url in ("https://", "https:///x", "https://[", "https://a b.com", "http://example.com"):
            bad = [{"url": url, "title": "a"}, GOOD["sources"][1]]
            self.assertTrue(errors(dict(GOOD, sources=bad)), url)

    def test_unstated_number_is_only_a_warning(self):
        record = dict(GOOD, days_to_cash=37)
        self.assertEqual(errors(record), [])
        self.assertEqual(len(precheck.check(record)), 1)

    def test_thousands_separator(self):
        self.assertIn(1200.0, precheck.numbers_in("about 1,200 firms"))

    def test_abbreviated_numbers_are_not_read(self):
        for text in ("12k customers", "1.5k", "1,200k", "12m", "3,10"):
            self.assertEqual(precheck.numbers_in(text), set(), text)

    def test_numbers_before_punctuation(self):
        self.assertEqual(precheck.numbers_in("costs 20. Then 5%, USD 60, (90) 3/10/25"),
                         {20.0, 5.0, 60.0, 90.0, 3.0, 10.0, 25.0})

    def test_broken_sources_are_errors_not_crashes(self):
        for bad in (None, [{"url": None}, {"url": 5, "title": None}], ["x", None], [{}]):
            self.assertTrue(errors(dict(GOOD, sources=bad)), bad)

    def test_cost_not_below_price(self):
        self.assertTrue(errors(dict(GOOD, cost_usd_month=60)))

    def test_bool_and_float_are_not_whole_numbers(self):
        self.assertTrue(errors(dict(GOOD, customers=True)))
        self.assertTrue(errors(dict(GOOD, wtp_usd_month=60.5)))

    def test_sources(self):
        same = [{"url": "https://example.com/a"}] * 2
        self.assertTrue(errors(dict(GOOD, sources=same)))
        self.assertTrue(errors(dict(GOOD, sources="x")))

    def test_too_long(self):
        self.assertTrue(errors(dict(GOOD, risks="x" * 601)))

    def test_scenarios(self):
        out = precheck.scenarios(43, 19, 7)
        self.assertEqual((out["size"], out["margin_10"]), (9804, 619.2))

    def test_exit_codes(self):
        quiet = io.StringIO()
        with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
            json.dump(GOOD, handle)
            handle.flush()
            with contextlib.redirect_stdout(quiet):
                self.assertEqual(precheck.main(["x", handle.name]), 0)
        with contextlib.redirect_stderr(quiet):
            self.assertEqual(precheck.main(["x", "/nonexistent.json"]), 2)


if __name__ == "__main__":
    unittest.main()
