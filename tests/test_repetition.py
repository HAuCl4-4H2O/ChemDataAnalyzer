import math
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from chemdatanalyzer.data import DataValidationError
from chemdatanalyzer.repetition import RepeatedMeasurement, analyze_repetition
from chemdatanalyzer.workbook import write_repetition_workbook


DIRECT_PARAMETERS = {
    "analyte_volume": 25.0,
    "titrant_concentration": 0.2,
    "analyte_coefficient": 1.0,
    "titrant_coefficient": 2.0,
}
BACK_PARAMETERS = {
    "analyte_volume": 25.0,
    "titrant_concentration": 0.1,
    "excess_concentration": 0.1,
    "excess_volume": 50.0,
    "analyte_coefficient": 1.0,
    "excess_primary_coefficient": 2.0,
    "excess_back_coefficient": 1.0,
    "titrant_coefficient": 1.0,
}


def volumes(*values):
    return [RepeatedMeasurement("sample_A", value) for value in values]


class RepetitionTests(unittest.TestCase):
    def test_direct_titration_matches_hand_calculation(self):
        analysis = analyze_repetition(
            volumes(10.0, 12.0, 14.0), "direct", parameters=DIRECT_PARAMETERS
        )
        volume_stats = analysis.measurement_statistics[0]
        result = analysis.results[0]

        self.assertAlmostEqual(volume_stats.mean, 12.0)
        self.assertAlmostEqual(volume_stats.sample_variance, 4.0)
        self.assertAlmostEqual(volume_stats.stddev, 2.0)
        self.assertAlmostEqual(
            volume_stats.mean_standard_uncertainty, 2.0 / math.sqrt(3.0)
        )
        self.assertAlmostEqual(result.mean, 0.048)
        self.assertEqual(
            [round(item.value, 10) for item in analysis.result_measurements],
            [0.04, 0.048, 0.056],
        )
        self.assertAlmostEqual(
            result.mean_standard_uncertainty, 0.004 * 2.0 / math.sqrt(3.0)
        )
        self.assertAlmostEqual(result.rsd_percent, volume_stats.rsd_percent)
        self.assertEqual(analysis.measurement_unit, "mL")
        self.assertEqual(analysis.result_unit, "mol/L")

    def test_back_titration_matches_hand_calculation(self):
        analysis = analyze_repetition(
            volumes(10.0, 12.0, 14.0), "back", parameters=BACK_PARAMETERS
        )
        result = analysis.results[0]

        self.assertEqual(
            [round(item.value, 10) for item in analysis.result_measurements],
            [0.08, 0.076, 0.072],
        )
        self.assertAlmostEqual(result.mean, 0.076)
        self.assertAlmostEqual(result.stddev, 0.004)
        self.assertAlmostEqual(
            result.mean_standard_uncertainty, 0.004 / math.sqrt(3.0)
        )
        self.assertAlmostEqual(result.rsd_percent, 0.004 / 0.076 * 100.0)

    def test_single_measurement_leaves_uncertainty_undefined(self):
        analysis = analyze_repetition(volumes(5.0), unit="mL")
        result = analysis.results[0]
        self.assertEqual(result.mean, 5.0)
        self.assertIsNone(result.sample_variance)
        self.assertIsNone(result.stddev)
        self.assertIsNone(result.mean_standard_uncertainty)
        self.assertIsNone(result.rsd_percent)
        self.assertEqual(result.reported_result, "5")
        self.assertIn("n >= 2", result.warning)

    def test_zero_mean_and_sample_order(self):
        analysis = analyze_repetition(
            [
                RepeatedMeasurement("B", -1.0),
                RepeatedMeasurement("A", 2.0),
                RepeatedMeasurement("B", 1.0),
            ]
        )
        self.assertEqual([item.sample_id for item in analysis.results], ["B", "A"])
        self.assertEqual(analysis.results[0].mean, 0.0)
        self.assertIsNone(analysis.results[0].rsd_percent)

    def test_rejects_negative_back_titration_consumption(self):
        with self.assertRaisesRegex(DataValidationError, "第 1 行.*消耗量为负"):
            analyze_repetition(volumes(60.0), "back", parameters=BACK_PARAMETERS)

    def test_rejects_nonpositive_parameters_and_volumes(self):
        invalid = dict(DIRECT_PARAMETERS, analyte_volume=0.0)
        with self.assertRaisesRegex(DataValidationError, "analyte_volume"):
            analyze_repetition(volumes(10.0), "direct", parameters=invalid)
        with self.assertRaisesRegex(DataValidationError, "滴定体积必须大于零"):
            analyze_repetition(volumes(0.0), "direct", parameters=DIRECT_PARAMETERS)

    def test_back_titration_tolerates_roundoff_at_zero_consumption(self):
        parameters = dict(
            BACK_PARAMETERS,
            titrant_concentration=0.0001,
            excess_concentration=0.0001,
            excess_volume=1.0,
            excess_back_coefficient=1.0,
            titrant_coefficient=13.0,
        )

        analysis = analyze_repetition(volumes(13.0), "back", parameters=parameters)

        self.assertEqual(analysis.results[0].mean, 0.0)

    def test_statistics_overflow_is_a_validation_error(self):
        with self.assertRaisesRegex(DataValidationError, "有限数值范围"):
            analyze_repetition(volumes(1e308, 1e308))

    def test_solid_assay_uses_each_sample_mass_and_molar_mass(self):
        measurements = [
            RepeatedMeasurement("sample_A", volume, 0.2)
            for volume in (10.0, 12.0, 14.0)
        ]

        analysis = analyze_repetition(
            measurements,
            "solid",
            parameters={
                "titrant_concentration": 0.1,
                "analyte_coefficient": 1.0,
                "titrant_coefficient": 2.0,
            },
            chemical_formula="Na₂CO₃",
        )

        self.assertEqual(analysis.chemical_formula, "Na2CO3")
        self.assertEqual(analysis.measurement_unit, "mL")
        self.assertEqual(analysis.result_unit, "%")
        self.assertAlmostEqual(dict(analysis.parameters)["molar_mass"], 105.988)
        self.assertEqual(
            [round(item.value, 6) for item in analysis.result_measurements],
            [26.497, 31.7964, 37.0958],
        )
        self.assertAlmostEqual(analysis.results[0].mean, 31.7964)
        self.assertAlmostEqual(analysis.results[0].stddev, 5.2994)
        self.assertAlmostEqual(
            analysis.results[0].mean_standard_uncertainty,
            5.2994 / math.sqrt(3.0),
        )

    def test_solid_standardization_uses_individual_weighed_masses(self):
        analysis = analyze_repetition(
            [
                RepeatedMeasurement("standard_A", 20.0, 0.105988),
                RepeatedMeasurement("standard_A", 20.0, 0.211976),
            ],
            "standardize",
            parameters={"analyte_coefficient": 1.0, "titrant_coefficient": 2.0},
            chemical_formula="Na2CO3",
        )

        self.assertEqual(analysis.result_unit, "mol/L")
        self.assertAlmostEqual(analysis.result_measurements[0].value, 0.1)
        self.assertAlmostEqual(analysis.result_measurements[1].value, 0.2)
        self.assertAlmostEqual(analysis.results[0].mean, 0.15)
        self.assertAlmostEqual(analysis.results[0].mean_standard_uncertainty, 0.05)

    def test_identical_standardization_results_have_zero_variability(self):
        analysis = analyze_repetition(
            [RepeatedMeasurement("standard_A", 20.0, 0.105988)] * 3,
            "standardize",
            parameters={"analyte_coefficient": 1.0, "titrant_coefficient": 2.0},
            chemical_formula="Na2CO3",
        )

        result = analysis.results[0]
        self.assertEqual(result.mean, 0.1)
        self.assertEqual(result.sample_variance, 0.0)
        self.assertEqual(result.stddev, 0.0)
        self.assertEqual(result.mean_standard_uncertainty, 0.0)
        self.assertEqual(result.rsd_percent, 0.0)
        self.assertEqual(result.reported_result, "0.1 ± 0")

    def test_solid_methods_require_formula_and_positive_mass(self):
        with self.assertRaisesRegex(DataValidationError, "化学式"):
            analyze_repetition(
                [RepeatedMeasurement("sample_A", 20.0, 0.2)],
                "solid",
                parameters={
                    "titrant_concentration": 0.1,
                    "analyte_coefficient": 1.0,
                    "titrant_coefficient": 2.0,
                },
            )
        with self.assertRaisesRegex(DataValidationError, "称样质量"):
            analyze_repetition(
                [RepeatedMeasurement("sample_A", 20.0, 0.0)],
                "solid",
                parameters={
                    "titrant_concentration": 0.1,
                    "analyte_coefficient": 1.0,
                    "titrant_coefficient": 2.0,
                },
                chemical_formula="Na2CO3",
            )

    def test_writes_traceable_repetition_workbook(self):
        analysis = analyze_repetition(
            volumes(10.0, 12.0, 14.0), "direct", parameters=DIRECT_PARAMETERS
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "repeat.xlsx"
            write_repetition_workbook(path, analysis)
            workbook = load_workbook(path, data_only=True)
            self.assertEqual(
                workbook.sheetnames, ["Measurements", "Summary", "Results", "Settings"]
            )
            self.assertEqual(workbook.active.title, "Results")
            self.assertEqual(workbook["Measurements"]["C2"].value, 10.0)
            self.assertAlmostEqual(workbook["Measurements"]["E2"].value, 0.04)
            self.assertAlmostEqual(
                workbook["Summary"]["F2"].value, 2.0 / math.sqrt(3.0)
            )
            self.assertAlmostEqual(workbook["Results"]["C2"].value, 0.048)
            self.assertEqual(workbook["Results"]["H2"].value, "mol/L")
            self.assertIn("±", workbook["Results"]["I2"].value)


if __name__ == "__main__":
    unittest.main()
