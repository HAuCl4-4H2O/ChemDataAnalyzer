import tempfile
import unittest
from pathlib import Path

from chemdatanalyzer.data import DataValidationError, read_measurements


EXAMPLE_PATH = Path(__file__).resolve().parents[1] / "examples" / "basic.csv"


class CsvReadingTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.path = Path(self.temporary_directory.name) / "input.csv"

    def write_csv(self, content):
        with open(self.path, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)

    def test_reads_example_measurements(self):
        measurements = read_measurements(EXAMPLE_PATH)

        self.assertEqual(len(measurements), 5)
        self.assertEqual(measurements[0].sample_id, "std_0")
        self.assertEqual(measurements[0].concentration, 0.0)
        self.assertEqual(measurements[0].response, 0.5)
        self.assertIsNone(measurements[-1].concentration)
        self.assertEqual(measurements[-1].response, 2.6)

    def test_accepts_utf8_bom(self):
        with open(self.path, "w", encoding="utf-8-sig", newline="") as handle:
            handle.write(
                "sample_id,sample_type,concentration,response\n"
                "std_0,standard,0,0.5\n"
            )

        measurements = read_measurements(self.path)

        self.assertEqual(measurements[0].sample_id, "std_0")

    def test_rejects_missing_required_header(self):
        self.write_csv("sample_id,sample_type,response\nstd_0,standard,0.5\n")

        with self.assertRaisesRegex(DataValidationError, "concentration"):
            read_measurements(self.path)

    def test_rejects_duplicate_header(self):
        self.write_csv(
            "sample_id,sample_type,concentration,response,response\n"
            "std_0,standard,0,0.5,0.6\n"
        )

        with self.assertRaisesRegex(DataValidationError, "重复字段"):
            read_measurements(self.path)

    def test_rejects_file_without_records(self):
        self.write_csv("sample_id,sample_type,concentration,response\n")

        with self.assertRaisesRegex(DataValidationError, "没有测量记录"):
            read_measurements(self.path)

    def test_rejects_invalid_rows_with_line_number(self):
        cases = [
            (
                "empty sample id",
                ",standard,0,0.5\n",
                "sample_id 不能为空",
            ),
            (
                "invalid sample type",
                "std_0,blank,0,0.5\n",
                "sample_type",
            ),
            (
                "missing standard concentration",
                "std_0,standard,,0.5\n",
                "concentration 不能为空",
            ),
            (
                "unknown with concentration",
                "sample_A,unknown,1,2.5\n",
                "必须留空",
            ),
            (
                "invalid response",
                "std_0,standard,0,not-a-number\n",
                "response 必须是数值",
            ),
            (
                "non-finite response",
                "std_0,standard,0,NaN\n",
                "有限数值",
            ),
            (
                "missing response value",
                "std_0,standard,0\n",
                "response 不能为空",
            ),
            (
                "extra value",
                "std_0,standard,0,0.5,extra\n",
                "列数超过表头",
            ),
        ]
        header = "sample_id,sample_type,concentration,response\n"
        for name, row, message in cases:
            with self.subTest(name=name):
                self.write_csv(header + row)
                with self.assertRaises(DataValidationError) as context:
                    read_measurements(self.path)
                self.assertIn("第 2 行", str(context.exception))
                self.assertIn(message, str(context.exception))


if __name__ == "__main__":
    unittest.main()
