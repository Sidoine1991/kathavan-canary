import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analyze_canaries import first_stop, should_stop


def sample(base_requests, base_errors, canary_requests, canary_errors):
    return {
        "baseline": {"requests": base_requests, "errors_5xx": base_errors},
        "canary": {"requests": canary_requests, "errors_5xx": canary_errors},
    }


class CanaryRuleTests(unittest.TestCase):
    def test_stops_for_large_error_rate_excess_with_enough_traffic(self):
        self.assertTrue(should_stop(1000, 10, 200, 5, 100, 0.0075))

    def test_waits_when_canary_sample_is_too_small(self):
        self.assertFalse(should_stop(1000, 0, 99, 10, 100, 0.0075))

    def test_does_not_stop_when_canary_rate_is_not_higher(self):
        self.assertFalse(should_stop(1000, 10, 200, 2, 100, 0.0075))

    def test_requires_two_consecutive_bad_minutes(self):
        minutes = {
            0: sample(1000, 0, 200, 4),
            1: sample(1000, 0, 200, 0),
            2: sample(1000, 0, 200, 4),
            3: sample(1000, 0, 200, 4),
        }
        self.assertEqual(first_stop(minutes, 100, 0.0075, 2), 3)


if __name__ == "__main__":
    unittest.main()
