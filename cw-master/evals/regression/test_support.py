"""Synthetic per-claim citation checks. No papers, coursework or network needed."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = next(p / "scripts" for p in Path(__file__).resolve().parents
               if (p / "scripts/check_support.py").is_file())
sys.path.insert(0, str(SCRIPTS))
from check_support import audit


class Support(unittest.TestCase):
    def setUp(self):
        self.claim = dict(where="§2", text="样本中有三家店。", cites=["A"])
        self.source = dict(entry="Synthetic sample v1", bib="verified",
                           passages={"p2": "We studied three shops in May.", "p3": "Limitations."})
        self.review = dict(claim="C", source="A", text=self.claim["text"], entry=self.source["entry"],
                           view="full", level="direct", at="p2", quote="three shops",
                           why="The reported count is for the stated sample.")
        self.data = dict(claims={"C": self.claim}, sources={"A": self.source}, reviews=[self.review])

    def flags(self):
        result = audit(self.data)
        self.assertEqual(result["status"], "review")
        return {flag for row in result["rows"] for flag in row["flags"]}

    def test_reading_is_explicit_and_cannot_hide_cited_entry(self):
        self.data["sources"]["B"] = dict(entry="Other")
        self.assertEqual(self.flags(), {"uncited_entry"})
        self.data["sources"]["B"]["reading"] = True
        self.assertEqual(audit(self.data)["status"], "records_aligned")
        self.source["reading"] = True
        self.assertIn("cited_as_further_reading", self.flags())

    def test_one_good_source_does_not_clear_others(self):
        self.claim["cites"].append("B")
        self.data["sources"]["B"] = dict(entry="Replication", bib="verified",
                                         passages={"p4": "We studied two shops."})
        self.assertIn("missing_review", self.flags())
        other = dict(self.review, source="B", entry="Replication", at="p4", quote="two shops",
                     why="The count differs.")
        self.data["reviews"].append(other)
        for level in ("partial", "background", "unsupported", "contradicts", "unknown"):
            with self.subTest(level=level):
                other["level"] = level
                self.assertEqual(self.flags(), {level})
                self.assertEqual(audit(self.data)["rows"][0]["flags"], [])

    def test_missing_claim_review_and_dangling_citation(self):
        self.data["claims"]["D"] = dict(where="§3", text="Sales rose.", cites=["A", "X"])
        self.assertEqual(self.flags(), {"missing_review", "missing_entry", "bib_unknown"})
        self.claim["cites"] = []
        self.assertTrue({"no_citation", "orphan_review"} <= self.flags())

    def test_full_and_direct_are_independent_of_metadata(self):
        for bib in ("conflict", "unknown"):
            self.source["bib"] = bib
            self.assertEqual(self.flags(), {"bib_" + bib})
        self.source["bib"] = "verified"
        for view in ("none", "metadata", "abstract", "excerpt"):
            self.review["view"] = view
            self.assertEqual(self.flags(), {"limited_view"})
        self.review.clear()
        self.review.update(claim="C", source="A")
        self.assertTrue({"unknown", "limited_view", "unmatched_evidence"} <= self.flags())

    def test_revisions_do_not_reuse_review_by_id_alone(self):
        self.claim["text"] = "All shops saw sales rise."
        self.source["entry"] = "Synthetic sample v2"
        self.source["passages"]["p2"] = "Only two shops."
        self.assertEqual(self.flags(), {"claim_mismatch", "source_mismatch", "unmatched_evidence"})

    def test_exact_locator_quote_and_reason_required(self):
        for change in (dict(at="p3"), dict(quote="four shops"), dict(quote="  "), dict(at="")):
            with self.subTest(change=change):
                self.data["reviews"] = [dict(self.review, **change)]
                self.assertEqual(self.flags(), {"unmatched_evidence"})
        self.data["reviews"] = [dict(self.review, why="")]
        self.source.pop("passages")
        self.assertEqual(self.flags(), {"unmatched_evidence", "missing_reason"})

    def test_reject_ambiguous_input(self):
        for update in (dict(claims={}), dict(reviews=[self.review, deepcopy(self.review)]),
                       dict(reviews=[dict(self.review, level="ok")]), dict(extra=True),
                       dict(claims={"C": dict(self.claim, cites=["A", "A"])})):
            with self.subTest(update=update), self.assertRaises(ValueError):
                audit(dict(self.data, **update))

    def test_cli_scope_and_exit_codes(self):
        for code, data in ((0, self.data), (1, dict(self.data, reviews=[])), (2, None)):
            raw = json.dumps(data, ensure_ascii=False) if data else '{"claims":{},"claims":{}}'
            run = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check_support.py")],
                                 input=raw.encode(), capture_output=True)
            self.assertEqual(run.returncode, code, run.stderr)
            result = json.loads(run.stdout)
            if code != 2:
                self.assertEqual(result["scope"], "records_only")
                self.assertNotIn("three shops", str(result))
            else:
                self.assertIn("Duplicate", result["error"])


if __name__ == "__main__":
    unittest.main()
