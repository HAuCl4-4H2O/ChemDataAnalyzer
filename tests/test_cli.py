import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from openpyxl import load_workbook

from chemdatanalyzer.cli import main


EXAMPLE_PATH = Path(__file__).resolve().parents[1] / "examples" / "basic.csv"


def sheet_records(sheet):
    headers = [cell.value for cell in sheet[1]]
    return [dict(zip(headers, values)) for values in sheet.iter_rows(min_row=2, values_only=True)]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.directory = Path(self.temporary_directory.name)

    def test_writes_complete_analysis_workbook(self):
        output_path = self.directory / "analysis.xlsx"
        stdout = io.StringIO()

        with redirect_stdout(stdout):
            exit_code = main([str(EXAMPLE_PATH), "--output", str(output_path)])

        self.assertEqual(exit_code, 0)
        self.assertEqual([path.name for path in self.directory.iterdir()], ["analysis.xlsx"])
        self.assertEqual(output_path.read_bytes()[:4], b"PK\x03\x04")

        workbook = load_workbook(output_path)
        self.assertEqual(
            workbook.sheetnames,
            ["Summary", "Calibration", "Results", "Uncertainty", "Plot"],
        )
        summaries = sheet_records(workbook["Summary"])
        by_id = {row["sample_id"]: row for row in summaries}
        self.assertEqual(by_id["sample_A"]["n"], 2)
        self.assertAlmostEqual(by_id["sample_A"]["mean_response"], 2.5)
        self.assertAlmostEqual(by_id["sample_A"]["mean_standard_uncertainty"], 0.1)
        self.assertIsNone(by_id["std_0"]["stddev_response"])

        calibration = sheet_records(workbook["Calibration"])[0]
        self.assertAlmostEqual(calibration["slope"], 2.0)
        self.assertAlmostEqual(calibration["intercept"], 0.5)
        self.assertAlmostEqual(calibration["slope_standard_uncertainty"], 0.0)
        self.assertAlmostEqual(calibration["intercept_standard_uncertainty"], 0.0)
        self.assertAlmostEqual(calibration["r_squared"], 1.0)
        self.assertEqual(calibration["point_count"], 3)

        results = sheet_records(workbook["Results"])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["sample_id"], "sample_A")
        self.assertAlmostEqual(results[0]["concentration"], 1.0)
        self.assertAlmostEqual(results[0]["concentration_standard_uncertainty"], 0.05)
        self.assertEqual(results[0]["reported_result"], "1 ± 0.05")
        self.assertIs(results[0]["is_extrapolated"], False)
        self.assertIsNone(results[0]["warning"])

        budget = sheet_records(workbook["Uncertainty"])
        self.assertEqual(len(budget), 4)
        response_row = next(
            row for row in budget if row["component"] == "unknown_mean_response"
        )
        self.assertAlmostEqual(response_row["variance_contribution"], 0.0025)
        self.assertAlmostEqual(response_row["variance_fraction"], 1.0)
        self.assertEqual(len(workbook["Plot"]._images), 1)
        self.assertEqual(workbook.active.title, "Plot")
        workbook.close()

    def test_formula_like_sample_id_remains_text(self):
        input_path = self.directory / "formula.csv"
        input_path.write_text(
            "sample_id,sample_type,concentration,response\n"
            "std_0,standard,0,0.5\n"
            "std_1,standard,1,2.5\n"
            "std_2,standard,2,4.5\n"
            "=1+1,unknown,,2.4\n"
            "=1+1,unknown,,2.6\n",
            encoding="utf-8",
        )
        output_path = self.directory / "analysis.xlsx"

        with redirect_stdout(io.StringIO()):
            exit_code = main([str(input_path), "--output", str(output_path)])

        self.assertEqual(exit_code, 0)
        workbook = load_workbook(output_path, data_only=False)
        cell = workbook["Summary"]["A5"]
        self.assertEqual(cell.value, "=1+1")
        self.assertEqual(cell.data_type, "s")
        workbook.close()

    def test_writes_csv_to_stdout(self):
        stdout = io.StringIO()

        with redirect_stdout(stdout):
            exit_code = main([str(EXAMPLE_PATH)])

        self.assertEqual(exit_code, 0)
        rows = list(csv.DictReader(io.StringIO(stdout.getvalue())))
        self.assertEqual(len(rows), 4)

    def test_rejects_non_xlsx_output(self):
        output_path = self.directory / "analysis.csv"
        stderr = io.StringIO()

        with redirect_stderr(stderr):
            exit_code = main([str(EXAMPLE_PATH), "--output", str(output_path)])

        self.assertEqual(exit_code, 1)
        self.assertIn(".xlsx", stderr.getvalue())
        self.assertFalse(output_path.exists())

    def test_refuses_to_overwrite_input(self):
        input_path = self.directory / "input.csv"
        original = EXAMPLE_PATH.read_bytes()
        input_path.write_bytes(original)
        stderr = io.StringIO()

        with redirect_stderr(stderr):
            exit_code = main([str(input_path), "--output", str(input_path)])

        self.assertEqual(exit_code, 1)
        self.assertIn("不能覆盖输入", stderr.getvalue())
        self.assertEqual(input_path.read_bytes(), original)

    def test_invalid_input_returns_error(self):
        input_path = self.directory / "invalid.csv"
        input_path.write_text(
            "sample_id,sample_type,concentration,response\n"
            "std_0,standard,0,invalid\n",
            encoding="utf-8",
        )
        stderr = io.StringIO()

        with redirect_stderr(stderr):
            exit_code = main([str(input_path)])

        self.assertEqual(exit_code, 1)
        self.assertIn("第 2 行", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
