import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from chemdatanalyzer.calibration import calculate_unknown_results, fit_calibration
from chemdatanalyzer.data import read_measurements
from chemdatanalyzer.plotting import PlotOptions, plot_calibration
from chemdatanalyzer.stats import summarize_samples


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

    def test_applies_titles_units_and_unknown_points(self):
        measurements = read_measurements(EXAMPLE_PATH)
        curve = fit_calibration(measurements)
        results = calculate_unknown_results(summarize_samples(measurements), curve)
        options = PlotOptions(
            title="Fe²⁺浓度-吸光度工作曲线",
            title_position="bottom",
            show_unknowns=True,
            x_label="c(Fe²⁺)",
            x_unit="mg·mL⁻¹",
            y_label="吸光度 A",
        )
        captured = {}

        def inspect_figure(figure, destination, **kwargs):
            captured["title"] = [text.get_text() for text in figure.texts]
            captured["x_label"] = figure.axes[0].get_xlabel()
            captured["y_label"] = figure.axes[0].get_ylabel()
            captured["scatter_count"] = len(figure.axes[0].collections)
            captured["annotation"] = " ".join(
                text.get_text() for text in figure.axes[0].texts
            )

        with patch("matplotlib.figure.Figure.savefig", new=inspect_figure):
            plot_calibration(
                measurements, curve, "unused.png", results=results, options=options
            )

        self.assertEqual(captured["title"], [options.title])
        self.assertEqual(captured["x_label"], "c(Fe²⁺) / (mg·mL⁻¹)")
        self.assertEqual(captured["y_label"], "吸光度 A")
        self.assertEqual(captured["scatter_count"], 2)
        self.assertIn("sample_A", captured["annotation"])
        self.assertNotIn("standard uncertainty", captured["annotation"])


if __name__ == "__main__":
    unittest.main()
