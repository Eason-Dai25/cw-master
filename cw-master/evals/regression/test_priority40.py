"""Synthetic regression cases for dependency-aware revision planning."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "scripts/prioritize.py").is_file())
sys.path.insert(0, str(ROOT / "scripts"))
from prioritize import plan


def issue(**changes):
    return dict(dict(required=False, impact="medium", minutes=5, risk="low",
                     words=0, basis="Q2 comparison"), **changes)


class Priority40(unittest.TestCase):
    def test_reserve_time_for_word_limit(self):
        result = plan(dict(minutes=15, words_left=0, items=dict(
            fix=issue(required=True, minutes=10, words=40), polish=issue(),
            trim=issue(impact="low", words=-40))))
        self.assertEqual(result["order"], ["fix", "trim"])
        self.assertEqual((result["minutes_left"], result["words_left"]), (0, 0))
        self.assertEqual(result["deferred"], {"polish": "time"})

    def test_infeasible_goal_does_not_promote_its_dependency(self):
        result = plan(dict(minutes=6, items=dict(
            A=issue(minutes=2, impact="low"), B=issue(minutes=7, impact="high", needs=["A"]),
            C=issue())))
        self.assertEqual(result["order"], ["C"])
        self.assertEqual(result["deferred"], {"A": "time", "B": "prerequisite"})

    def test_transitive_cost_exceeds_budget(self):
        result = plan(dict(minutes=6, items=dict(
            A=issue(minutes=2, impact="low"), B=issue(minutes=2, impact="low", needs=["A"]),
            C=issue(minutes=3, impact="high", needs=["B"]), D=issue())))
        self.assertEqual(result["order"], ["D"])

    def test_shared_prerequisite_charged_once(self):
        result = plan(dict(minutes=15, items=dict(
            A=issue(), B=issue(required=True, needs=["A"]), C=issue(required=True, needs=["A"]))))
        self.assertEqual(result["essential"], ["A", "B", "C"])
        self.assertEqual(result["minutes_left"], 0)

    def test_no_polish_when_limit_cannot_be_met(self):
        result = plan(dict(minutes=10, words_left=0, items=dict(
            fix=issue(required=True, words=10), polish=issue(), trim=issue(minutes=6, words=-10))))
        self.assertEqual((result["order"], result["status"]), (["fix"], "over_budget"))
        self.assertEqual(result["words_left"], -10)

    def test_full_trim_beats_partial_trim(self):
        result = plan(dict(minutes=5, words_left=-20, items=dict(
            tiny=issue(minutes=1, words=-10, impact="high"), enough=issue(words=-20))))
        self.assertEqual(result["order"], ["enough"])

    def test_trim_accounts_for_prerequisite_words(self):
        result = plan(dict(minutes=6, words_left=-20, items=dict(
            source=issue(minutes=1, words=5), trim=issue(words=-25, needs=["source"]))))
        self.assertEqual(result["order"], ["source", "trim"])
        self.assertEqual(result["words_left"], 0)

    def test_protect_evidence_and_continue_unrelated_work(self):
        result = plan(dict(items=dict(
            erase=issue(protected=True), rewrite=issue(required=True, needs=["erase"]),
            other=issue(required=True))))
        self.assertEqual(result["blocked_required"], ["rewrite"])
        self.assertEqual(result["deferred"], {"erase": "protected", "rewrite": "prerequisite"})
        self.assertEqual(result["order"], ["other"])

    def test_qualitative_ranking_requires_no_invented_costs(self):
        row = dict(required=False, impact="high", risk="low", basis="Q1 comparison")
        items = dict(A=dict(row, impact="low"), B=row)
        self.assertEqual(plan(dict(items=items))["order"], ["B", "A"])
        for budget in (dict(minutes=5), dict(words_left=0)):
            with self.assertRaises(ValueError):
                plan(dict(items=items, **budget))

    def test_blocked_requirement_cli(self):
        data = dict(items=dict(erase=issue(required=True, protected=True)))
        p = subprocess.run([sys.executable, "-B", ROOT / "scripts/prioritize.py"],
                           input=json.dumps(data).encode(), capture_output=True)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout)["status"], "review")
