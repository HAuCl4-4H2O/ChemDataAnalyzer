from pathlib import Path
from typing import BinaryIO, Iterable, Union

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .calibration import CalibrationCurve
from .data import Measurement


def plot_calibration(
    measurements: Iterable[Measurement],
    curve: CalibrationCurve,
    destination: Union[str, Path, BinaryIO],
) -> None:
    standards = [
        measurement for measurement in measurements
        if measurement.sample_type == "standard"
    ]
    concentrations = [float(measurement.concentration) for measurement in standards]
    responses = [measurement.response for measurement in standards]

    figure, axes = plt.subplots(figsize=(10, 6))
    try:
        axes.scatter(
            concentrations,
            responses,
            color="#0072B2",
            s=70,
            zorder=3,
            label="Experimental data",
        )
        line_x = [curve.min_concentration, curve.max_concentration]
        line_y = [curve.slope * x + curve.intercept for x in line_x]
        axes.plot(
            line_x,
            line_y,
            color="#D55E00",
            linewidth=2,
            label="Linear fit",
        )

        sign = "+" if curve.intercept >= 0.0 else "-"
        r_squared_text = (
            "undefined" if curve.r_squared is None else f"{curve.r_squared:.4f}"
        )
        slope_text = f"{curve.slope:.5f}"
        intercept_text = f"{curve.intercept:.5f}"
        uncertainty_note = ""
        if (
            curve.slope_standard_uncertainty is not None
            and curve.intercept_standard_uncertainty is not None
        ):
            slope_text += f" ± {curve.slope_standard_uncertainty:.5f}"
            intercept_text += f" ± {curve.intercept_standard_uncertainty:.5f}"
            uncertainty_note = "\n± = standard uncertainty"
        annotation = (
            f"y = {curve.slope:.4f}x {sign} {abs(curve.intercept):.4f}\n"
            f"Slope = {slope_text}\n"
            f"Intercept = {intercept_text}\n"
            f"R² = {r_squared_text}{uncertainty_note}"
        )
        axes.text(
            0.03,
            0.97,
            annotation,
            transform=axes.transAxes,
            verticalalignment="top",
            bbox={
                "boxstyle": "round,pad=0.5",
                "facecolor": "white",
                "edgecolor": "0.7",
                "alpha": 0.9,
            },
        )
        axes.set_xlabel("Concentration")
        axes.set_ylabel("Response")
        axes.set_title("Calibration curve")
        axes.grid(True, linestyle="--", linewidth=0.7, alpha=0.35)
        axes.legend(loc="lower right")
        figure.tight_layout()
        figure.savefig(destination, dpi=200, bbox_inches="tight", format="png")
    finally:
        plt.close(figure)
