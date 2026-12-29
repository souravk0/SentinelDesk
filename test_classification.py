"""Isolated boundary fixtures for policy 1.0.0."""
import unittest

from classification import classify


class RuleTests(unittest.TestCase):
    def test_failure_boundaries(self):
        for failures, successes, expected in [
            (9, 1, "Routine"), (10, 10, "Elevated"), (10, 11, "Routine"),
            (11, 10, "Elevated"), (100, None, "Unknown"), (10, 0, "Unknown"),
        ]:
            with self.subTest(failures=failures, successes=successes):
                result = classify("login_failure", failures, successes)
                self.assertEqual(result.priority, expected)
                self.assertEqual(result.incident_severity, "Unknown")
                self.assertEqual(result.version, "1.0.0")

    def test_lockout_boundary(self):
        for count, expected in [(2, "Routine"), (3, "Elevated"), (4, "Elevated")]:
            self.assertEqual(classify("account_lockout", count).priority, expected)

    def test_unknown_inputs(self):
        for category, count in [("login_success", 99), ("other", 3), ("account_lockout", 0)]:
            self.assertEqual(classify(category, count).priority, "Unknown")
