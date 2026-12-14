import math
import unittest
from pathlib import Path

from chemdatanalyzer.data import DataValidationError, Measurement, read_measurements
from chemdatanalyzer.stats import summarize_samples


EXAMPLE_PATH = Path(__file__).resolve().parents[1] / "examples" / "basic.csv"


class SummaryTests(unittest.TestCase):
    def test_matches_hand_calculated_example(self):
        summaries = summarize_samples(read_measurements(EXAMPLE_PATH))
        by_id = {summary.sample_id: summary for summary in summaries}

        self.assertEqual(
            [summary.sample_id for summary in summaries],
            ["std_0", "std_1", "std_2", "sample_A"],
        )
        self.assertIsNone(by_id["std_0"].stddev_response)
        self.assertIsNone(by_id["std_0"].mean_standard_uncertainty)
        self.assertIsNone(by_id["std_0"].rsd_percent)

        sample = by_id["sample_A"]
        self.assertEqual(sample.n, 2)
        self.assertAlmostEqual(sample.mean_response, 2.5)
        self.assertAlmostEqual(sample.stddev_response, math.sqrt(0.02))
        self.assertAlmostEqual(sample.mean_standard_uncertainty, 0.1)
        self.assertAlmostEqual(sample.rsd_percent, math.sqrt(0.02) / 2.5 * 100)

    def test_calculates_sample_standard_deviation(self):
        measurements = [
            Measurement("sample_A", "unknown", None, response)
            for response in (1.0, 2.0, 3.0)
        ]

        summary = summarize_samples(measurements)[0]

        self.assertEqual(summary.n, 3)
        self.assertAlmostEqual(summary.mean_response, 2.0)
        self.assertAlmostEqual(summary.stddev_response, 1.0)
        self.assertAlmostEqual(summary.rsd_percent, 50.0)

    def test_zero_mean_has_undefined_rsd(self):
        measurements = [
            Measurement("sample_A", "unknown", None, -1.0),
            Measurement("sample_A", "unknown", None, 1.0),
        ]

        summary = summarize_samples(measurements)[0]

        self.assertEqual(summary.mean_response, 0.0)
        self.assertAlmostEqual(summary.stddev_response, math.sqrt(2.0))
        self.assertIsNone(summary.rsd_percent)

    def test_negative_mean_uses_absolute_value_for_rsd(self):
        measurements = [
            Measurement("sample_A", "unknown", None, -3.0),
            Measurement("sample_A", "unknown", None, -1.0),
        ]

        summary = summarize_samples(measurements)[0]

        self.assertAlmostEqual(summary.mean_response, -2.0)
        self.assertAlmostEqual(summary.stddev_response, math.sqrt(2.0))
        self.assertAlmostEqual(summary.rsd_percent, math.sqrt(2.0) / 2.0 * 100)

    def test_rejects_inconsistent_sample_type(self):
        measurements = [
            Measurement("sample_A", "standard", 1.0, 2.5),
            Measurement("sample_A", "unknown", None, 2.6),
        ]

        with self.assertRaisesRegex(DataValidationError, "sample_type"):
            summarize_samples(measurements)

    def test_rejects_inconsistent_standard_concentration(self):
        measurements = [
            Measurement("std_1", "standard", 1.0, 2.5),
            Measurement("std_1", "standard", 2.0, 4.5),
        ]

        with self.assertRaisesRegex(DataValidationError, "concentration 不一致"):
            summarize_samples(measurements)

    def test_empty_iterable_returns_empty_list(self):
        self.assertEqual(summarize_samples([]), [])


if __name__ == "__main__":
    unittest.main()
