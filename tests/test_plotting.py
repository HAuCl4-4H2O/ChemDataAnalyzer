import tempfile
import unittest
from pathlib import Path

from chemdatanalyzer.calibration import fit_calibration
from chemdatanalyzer.data import read_measurements
from chemdatanalyzer.plotting import plot_calibration


EXAMPLE_PATH = Path(__file__).resolve().parents[1] / "examples" / "basic.csv"


class PlottingTests(unittest.TestCase):
    def test_writes_nonempty_png(self):
        measurements = read_measurements(EXAMPLE_PATH)
        curve = fit_calibration(measurements)

        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "calibration.png"
            plot_calibration(measurements, curve, output_path)

            self.assertTrue(output_path.is_file())
            self.assertEqual(output_path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertGreater(output_path.stat().st_size, 5000)


if __name__ == "__main__":
    unittest.main()
