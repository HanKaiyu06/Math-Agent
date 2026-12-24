from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from qtrail import erdos850 as e
from qtrail.guard import Fault
from qtrail.study import case850, inspect, replay, review
from qtrail.vault import read_vault, render, Vault


class PositiveIntegers(TestCase):
    def test_radical_and_multiplicities(self):
        self.assertEqual(e.prime_factors(1), frozenset())
        self.assertEqual(e.rad(1), 1)
        self.assertEqual(e.prime_factors(2**3 * 3**2 * 5), {2, 3, 5})
        self.assertEqual(e.rad(360), 30)
        self.assertEqual(e.signature(1), (1, 2, 3))

    def test_reject_illegal_or_oversized_inputs(self):
        for invalid in (0, -4, None, "75", 75.0, False, True, 10003, 10**100):
            with self.subTest(value=invalid), self.assertRaises(Fault):
                e.rad(invalid)
        for m, n in ((0, 2), (-4, 2), (8, 8), (7, 6), (1, 10001), (1, True)):
            with self.assertRaises(Fault):
                e.compare(m, n)
        for n, k in ((1, 1), (10001, 2), (2, 3), (2000, 1501), (10, 0), (2.0, 2), (5, True)):
            with self.assertRaises(Fault):
                e.search(n, k)

    def test_known_two_term_example(self):
        pair = e.compare(75, 1215)
        self.assertEqual(pair["match_by_offset"], [True, True, False])
        self.assertEqual(pair["left"], [15, 38, 77])
        self.assertEqual(pair["right"], [15, 38, 1217])
        for k in (75, 1215):
            self.assertEqual(e.prime_factors(k), {3, 5})
            self.assertEqual(e.prime_factors(k+1), {2, 19})

    def test_upper_endpoint_and_last_two_terms(self):
        for n in (2, 7, 8, 9, 48, 120, 224, 1214, 1215):
            r = e.search(n, n)
            self.assertEqual(r["largest_term"], n+2)
            self.assertEqual(r["first_uncovered_n"], n+1)
            self.assertEqual(r["radicals_compared"], n+2)
            self.assertEqual(r["pairs_covered"], n*(n-1)//2)
            self.assertEqual(r["prefix_pairs"], r["direct_prefix_pairs"])
            self.assertEqual(r["triple_pairs"], r["direct_triple_pairs"])
            self.assertEqual([2, 8] in r["prefix_pairs"], n >= 8)
            self.assertEqual([75, 1215] in r["prefix_pairs"], n >= 1215)

    def test_all_prior_indices_in_a_bucket_synthetic_data(self):
        # Exercise actual positive triple hits without inventing integer examples.
        pairs = [[1, 2], [1, 3], [2, 3]]
        self.assertEqual(e._grouped([None, 1, 1, 1, 1, 1], 3), (pairs, pairs))

    def test_search_maximum_and_independent_method(self):
        r = e.search(10000, 1500)
        self.assertEqual(r["prefix_pairs"], [[2,8],[6,48],[14,224],[30,960],[75,1215],[62,3968]])
        self.assertEqual(r["triple_pairs"], [])
        self.assertEqual(r["direct_pairs"], 1124250)
        self.assertEqual(r["pairs_covered"], 49995000)
        self.assertEqual(r["evidence"], "finite_search")
        with patch.object(e, "sieve", side_effect=AssertionError), \
             patch.object(e, "_grouped", side_effect=AssertionError):
            self.assertEqual(e.naive(8)[1], [[2, 8]])

    def test_cross_check_fails_closed_even_with_no_triple_hits(self):
        values = e.sieve(20)
        values[22] += 1
        with patch.object(e, "sieve", return_value=values), self.assertRaises(Fault):
            e.search(20, 20)
        with patch.object(e, "_grouped", return_value=([], [])), self.assertRaises(Fault):
            e.search(8, 8)

    def test_replay_and_proof_boundaries(self):
        t = case850(1215, 80)
        item = t["rounds"][0]
        self.assertEqual(item["review"], {"decision": "pending"})
        with self.assertRaises(Fault):
            inspect(item["candidate"])  # The model cannot dispatch a research search.
        with self.assertRaises(Fault):
            review(item, "human_proof_reported", "未发现", "tester")
        review(item, "keep", "有限结果已查看", "tester")
        self.assertEqual(replay(t), t)
        self.assertEqual(item["automatic_proof"], "none")
        item["result"]["triple_pairs"].append([75, 1215])
        with self.assertRaises(Fault):
            replay(t)

    def test_case_notes_and_links(self):
        t = case850(1215, 100)
        docs = render(t)
        self.assertIn("15, 38, 1217", docs["Failures.md"])
        self.assertIn("n ≥ 1216", docs["R01-Tool.md"])
        self.assertIn("n ≥ 101", docs["R01-Tool.md"])
        self.assertIn("tow", docs["Reduction.md"])
        self.assertIn("正整数", docs["Problem.md"])
        self.assertIn("(-4,2)", docs["Sources.md"])
        for name, text in docs.items():
            for target in re.findall(r"\[\[([^\]|]+)", text):
                self.assertIn(target+".md", docs, name)
        with TemporaryDirectory() as root:
            vault = Vault(Path(root)/"case")
            vault.write(t)
            self.assertEqual(read_vault(vault.path), t)
