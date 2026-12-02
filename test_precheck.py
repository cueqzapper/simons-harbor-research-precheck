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

    def test_factor_ten_between_field_and_text(self):
        record = dict(GOOD, customers=2400)
        self.assertTrue(any("factor 10" in m for m in errors(record)))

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
