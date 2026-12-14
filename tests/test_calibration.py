import math
import unittest

from chemdatanalyzer.calibration import (
    CalibrationCurve,
    CalibrationError,
    calculate_unknown_results,
    fit_calibration,
)
from chemdatanalyzer.data import Measurement
from chemdatanalyzer.stats import SampleSummary


def standard(concentration, response, sample_id=None):
    return Measurement(
        sample_id or f"std_{concentration}",
        "standard",
        concentration,
        response,
    )


def make_curve(
    slope=2.0,
    intercept=0.5,
    r_squared=1.0,
    residual_stddev=0.0,
    slope_standard_uncertainty=0.0,
    intercept_standard_uncertainty=0.0,
    slope_intercept_covariance=0.0,
):
    return CalibrationCurve(
        slope=slope,
        intercept=intercept,
        r_squared=r_squared,
        point_count=3,
        min_concentration=0.0,
        max_concentration=2.0,
        residual_stddev=residual_stddev,
        slope_standard_uncertainty=slope_standard_uncertainty,
        intercept_standard_uncertainty=intercept_standard_uncertainty,
        slope_intercept_covariance=slope_intercept_covariance,
    )


def unknown_summary(sample_id, mean_response):
    return SampleSummary(
        sample_id=sample_id,
        sample_type="unknown",
        concentration=None,
        n=4,
        mean_response=mean_response,
        stddev_response=0.2,
        mean_standard_uncertainty=0.1,
        rsd_percent=4.0,
    )


class CalibrationTests(unittest.TestCase):
    def test_fits_non_perfect_line_with_hand_calculated_values(self):
        measurements = [
            standard(0.0, 1.0),
            standard(1.0, 2.0),
            standard(2.0, 2.0),
        ]

        curve = fit_calibration(measurements)

        self.assertEqual(curve.point_count, 3)
        self.assertAlmostEqual(curve.slope, 0.5)
        self.assertAlmostEqual(curve.intercept, 7.0 / 6.0)
        self.assertAlmostEqual(curve.r_squared, 0.75)
        self.assertEqual(curve.min_concentration, 0.0)
        self.assertEqual(curve.max_concentration, 2.0)
        self.assertAlmostEqual(curve.residual_stddev, math.sqrt(1.0 / 6.0))
        self.assertAlmostEqual(
            curve.slope_standard_uncertainty, math.sqrt(1.0 / 12.0)
        )
        self.assertAlmostEqual(
            curve.intercept_standard_uncertainty, math.sqrt(5.0 / 36.0)
        )
        self.assertAlmostEqual(curve.slope_intercept_covariance, -1.0 / 12.0)
        self.assertEqual(curve.residual_degrees_of_freedom, 1)

    def test_every_repeated_standard_record_is_a_fit_point(self):
        measurements = [
            standard(0.0, 0.0),
            standard(0.0, 0.0),
            standard(1.0, 2.0),
            standard(1.0, 2.0),
        ]

        curve = fit_calibration(measurements)

        self.assertEqual(curve.point_count, 4)
        self.assertAlmostEqual(curve.slope, 2.0)
        self.assertAlmostEqual(curve.intercept, 0.0)
        self.assertAlmostEqual(curve.r_squared, 1.0)
        self.assertAlmostEqual(curve.residual_stddev, 0.0)
        self.assertAlmostEqual(curve.slope_standard_uncertainty, 0.0)
        self.assertAlmostEqual(curve.intercept_standard_uncertainty, 0.0)
        self.assertAlmostEqual(curve.slope_intercept_covariance, 0.0)

    def test_requires_standard_records(self):
        with self.assertRaisesRegex(CalibrationError, "没有可用于拟合"):
            fit_calibration([Measurement("sample_A", "unknown", None, 2.5)])

    def test_requires_two_distinct_concentrations(self):
        measurements = [standard(1.0, 2.5), standard(1.0, 2.6)]

        with self.assertRaisesRegex(CalibrationError, "两个不同的标准浓度"):
            fit_calibration(measurements)

    def test_constant_response_has_undefined_r_squared(self):
        curve = fit_calibration([standard(0.0, 2.0), standard(1.0, 2.0)])

        self.assertEqual(curve.slope, 0.0)
        self.assertIsNone(curve.r_squared)

    def test_two_standard_points_have_undefined_regression_uncertainty(self):
        curve = fit_calibration([standard(0.0, 0.5), standard(1.0, 2.5)])

        self.assertAlmostEqual(curve.slope, 2.0)
        self.assertIsNone(curve.residual_stddev)
        self.assertIsNone(curve.slope_standard_uncertainty)
        self.assertIsNone(curve.intercept_standard_uncertainty)
        self.assertIsNone(curve.slope_intercept_covariance)

        result = calculate_unknown_results(
            [unknown_summary("sample_A", 2.5)], curve
        )[0]
        self.assertAlmostEqual(result.concentration, 1.0)
        self.assertIsNone(result.concentration_standard_uncertainty)
        self.assertIn("undefined", result.warning)

    def test_negative_intercept_equation_uses_minus_sign(self):
        curve = fit_calibration([standard(0.0, -1.0), standard(1.0, 1.0)])

        self.assertEqual(curve.equation, "y = 2x - 1")

    def test_calculates_unknown_concentration_and_standard_uncertainty(self):
        curve = make_curve()

        result = calculate_unknown_results(
            [unknown_summary("sample_A", 2.5)], curve
        )[0]

        self.assertAlmostEqual(result.concentration, 1.0)
        self.assertAlmostEqual(result.concentration_standard_uncertainty, 0.05)
        self.assertEqual(result.reported_result, "1 ± 0.05")
        self.assertFalse(result.is_extrapolated)
        self.assertEqual(result.warning, "")

    def test_combines_repeatability_and_correlated_calibration_terms(self):
        curve = fit_calibration(
            [standard(0.0, 1.0), standard(1.0, 2.0), standard(2.0, 2.0)]
        )

        result = calculate_unknown_results(
            [unknown_summary("sample_A", 2.0)], curve
        )[0]

        self.assertAlmostEqual(result.concentration, 5.0 / 3.0)
        self.assertAlmostEqual(
            result.concentration_standard_uncertainty, math.sqrt(277.0 / 675.0)
        )
        budget = {row.component: row for row in result.budget}
        self.assertAlmostEqual(
            budget["unknown_mean_response"].variance_contribution, 0.04
        )
        self.assertAlmostEqual(
            budget["calibration_slope"].variance_contribution, 25.0 / 27.0
        )
        self.assertAlmostEqual(
            budget["calibration_intercept"].variance_contribution, 5.0 / 9.0
        )
        self.assertAlmostEqual(
            budget["slope_intercept_covariance"].variance_contribution, -10.0 / 9.0
        )
        self.assertAlmostEqual(
            math.fsum(row.variance_fraction for row in result.budget), 1.0
        )

    def test_single_unknown_measurement_has_undefined_repeatability(self):
        summary = SampleSummary(
            sample_id="sample_A",
            sample_type="unknown",
            concentration=None,
            n=1,
            mean_response=2.5,
            stddev_response=None,
            mean_standard_uncertainty=None,
            rsd_percent=None,
        )

        result = calculate_unknown_results([summary], make_curve())[0]

        self.assertAlmostEqual(result.concentration, 1.0)
        self.assertIsNone(result.concentration_standard_uncertainty)
        self.assertEqual(result.budget, ())
        self.assertIn("undefined", result.warning)

    def test_marks_low_and_high_extrapolation(self):
        curve = make_curve()
        summaries = [
            unknown_summary("low", 0.4),
            unknown_summary("inside", 2.5),
            unknown_summary("high", 4.6),
        ]

        results = calculate_unknown_results(summaries, curve)

        self.assertTrue(results[0].is_extrapolated)
        self.assertFalse(results[1].is_extrapolated)
        self.assertTrue(results[2].is_extrapolated)
        self.assertIn("extrapolated", results[0].warning)

    def test_rejects_near_zero_slope_for_unknown_concentration(self):
        curve = make_curve(slope=1e-13)

        with self.assertRaisesRegex(CalibrationError, "斜率为零或接近零"):
            calculate_unknown_results([unknown_summary("sample_A", 2.5)], curve)

    def test_allows_fitting_result_without_unknown_samples(self):
        curve = make_curve(slope=0.0, r_squared=None)

        self.assertEqual(calculate_unknown_results([], curve), [])


if __name__ == "__main__":
    unittest.main()
