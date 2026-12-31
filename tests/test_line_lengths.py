import unittest

from gitkit.commands.line_lengths import find_optimal_length


class OptimalLengthTests(unittest.TestCase):
    def test_exact_rank_does_not_include_outlier(self):
        self.assertEqual(find_optimal_length([200] + [80] * 19), 80)

    def test_fractional_rank_rounds_up(self):
        self.assertEqual(find_optimal_length([60, 80, 100], 50), 80)

    def test_endpoints(self):
        self.assertEqual(find_optimal_length([60, 80, 100], 0), 60)
        self.assertEqual(find_optimal_length([60, 80, 100], 100), 100)
