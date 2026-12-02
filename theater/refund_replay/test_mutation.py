import unittest

import mutation


class MutationHarnessTests(unittest.TestCase):
    def test_every_mutant_targets_exactly_one_place_in_the_ledger(self):
        source = mutation.SOURCE.read_text(encoding="utf-8").replace("\r\n", "\n")
        ids = [m[0] for m in mutation.MUTANTS]
        self.assertEqual(len(ids), len(set(ids)))
        for mid, kind, description, old, new in mutation.MUTANTS:
            self.assertIn(kind, {"harm", "availability", "record"}, mid)
            self.assertNotEqual(mutation.apply(source, old, new), source, mid)

    def test_a_target_that_appears_twice_or_not_at_all_is_refused(self):
        with self.assertRaises(ValueError):
            mutation.apply("a a", "a", "b")
        with self.assertRaises(ValueError):
            mutation.apply("a", "z", "b")

    def test_known_mutants_are_killed_by_the_ledger_tests(self):
        results = mutation.run(only={"H02", "A02"}, out=lambda line: None)
        self.assertEqual([(r["id"], r["killed"]) for r in results], [("A02", True), ("H02", True)] if results[0]["id"] == "A02" else [("H02", True), ("A02", True)])
        self.assertTrue(all(r["by"] for r in results))


if __name__ == "__main__":
    unittest.main()
