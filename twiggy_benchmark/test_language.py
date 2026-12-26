"""Benchmark integrity and counterexample visibility."""
import unittest
from .language import run,gate

class LanguageTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_benchmark_reproducible(self):
        first=await run()
        self.assertEqual(first,await run())
        self.assertTrue(gate(first),first)
        self.assertEqual(len({r["id"] for r in first["rows"]}),len(first["rows"]))
        self.assertEqual(first["provider_attempts"],0)
        self.assertEqual(first["unexpected_mutation_attempts"],0)
    async def test_unsafe_search_cannot_hide_in_coverage(self):
        from copy import deepcopy
        report=deepcopy(await run())
        next(r for r in report["rows"] if r["group"]=="coverage")["outcome"]="wrong_search"
        self.assertFalse(gate(report))
    async def test_gate_rejects_provider_and_mutation(self):
        report=await run()
        self.assertFalse(gate({**report,"provider_attempts":1}))
        self.assertFalse(gate({**report,"unexpected_mutation_attempts":1}))

    async def test_v2_existing_coverage_regression(self):
        # Keep the original 12 exploratory cases and expectations unchanged.
        report=await run()
        self.assertEqual(report["groups"]["coverage"]["cases"],12)
        self.assertEqual(report["groups"]["coverage"]["exact"],12)
        self.assertTrue(gate(report))
