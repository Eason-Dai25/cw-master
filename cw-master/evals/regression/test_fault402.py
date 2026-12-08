"""Exercise opt-in fault plans against synthetic controls."""
import json
from statistics import median
import unittest

import test_fault_cases


class FaultPlans(unittest.TestCase):
    call = test_fault_cases.FaultCases.call

    def test_group_options_require_explicit_selection(self):
        self.call("--min", "0", "--max", "1", "--digits", "8192", code=2)
        self.call("--groups", "median", "--invalid-format", "bad", code=2)

    def test_invalid_format_checks_existing_and_absent_outputs(self):
        cases = self.call("--groups", "output", "--invalid-format", "bogus",
                          "--template", "report.{value}")["cases"]
        self.assertEqual([c["steps"][0]["initial"] for c in cases], ["absent", "sentinel"])
        for case in cases:
            self.assertEqual([s["action"] for s in case["steps"]],
                             ["prepare_outputs", "inspect", "submit", "inspect"])
            self.assertEqual(case["steps"][2]["input"], "report.bogus")
            self.assertIn("validation_before_first_write", case["observe"])
            self.assertIn("file_names_and_hashes", case["observe"])

    def test_extreme_preserves_tokens_and_bounds_expansion(self):
        cases = self.call("--groups", "extreme", "--template", "{value}\n")["cases"]
        self.assertEqual([c["steps"][0]["input"] for c in cases],
                         ["9" * 8192 + "\n", "1e9999\n", "-1e9999\n", "NaN\n"])
        custom = self.call("-", data=b'{"groups":["extreme"],"digits":32}')
        self.assertEqual(custom["cases"][0]["steps"][0]["input"], "9" * 32)
        for digits in (True, 0, -1, 1.5, 65537, "1e100"):
            with self.subTest(digits=digits):
                self.call("-", data=json.dumps(dict(groups=["extreme"], digits=digits)).encode(), code=2)
        self.call("--groups", "extreme", "--digits", "65536", "--template", "{value}\n", code=2)

    def test_long_list_and_invalid_tail(self):
        a, b = self.call("--groups", "sequence")["cases"]
        full, tail = (item["steps"][0]["input"] for item in (a, b))
        self.assertEqual(full, tail + "B")
        self.assertEqual(tail.count(","), 10000)
        self.assertTrue(tail.endswith(","))

    def test_imputation_distinguishes_group_and_pooled_results(self):
        case, = self.call("--groups", "median", "--key", "left", "--other-key", "right")["cases"]
        fixture, check = case["steps"]
        rows = fixture["rows"]
        self.assertEqual(set(rows), {"left", "right"})
        for values in rows.values():
            self.assertEqual(values.count(None), 1)
        observed = {k: [v for v in vs if v is not None] for k, vs in rows.items()}
        fills = {k: median(vs) for k, vs in observed.items()}
        pooled = median(v for vs in observed.values() for v in vs)
        self.assertEqual(check["expected_fills"], fills)
        self.assertEqual(check["pooled_median"], pooled)
        self.assertEqual(len({pooled, *fills.values()}), 3)

    def test_recovery_observed_before_replay(self):
        cases = self.call("--groups", "restart", "failure")["cases"]
        self.assertEqual(len(cases), 5)
        for case in cases:
            if case["group"] == "restart":
                self.assertEqual([s["action"] for s in case["steps"][5:8]],
                                 ["restart", "inspect", "submit"])
                self.assertIn("completed_key_before_retry", case["observe"])
        release = next(c for c in cases if c["id"] == "after_commit_release")
        self.assertIn("durable_before_cleanup", release["observe"])
        self.assertIn("cold_retry_without_live_retry", release["observe"])


if __name__ == "__main__":
    unittest.main()
