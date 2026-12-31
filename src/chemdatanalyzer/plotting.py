from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterable, Optional, Union

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .calibration import CalibrationCurve, UnknownResult
from .data import Measurement


@dataclass(frozen=True)
class PlotOptions:
    title: str = "Calibration curve"
    title_position: str = "top"
    show_unknowns: bool = False
    x_label: str = "Concentration"
    x_unit: str = ""
    y_label: str = "Response"
    y_unit: str = ""


def _axis_label(label: str, unit: str) -> str:
    return f"{label} / ({unit})" if unit else label


def plot_calibration(
    measurements: Iterable[Measurement],
    curve: CalibrationCurve,
    destination: Union[str, Path, BinaryIO],
    results: Iterable[UnknownResult] = (),
    options: Optional[PlotOptions] = None,
) -> None:
    options = options or PlotOptions()
    standards = [
        measurement for measurement in measurements
        if measurement.sample_type == "standard"
    ]
    concentrations = [float(measurement.concentration) for measurement in standards]
    responses = [measurement.response for measurement in standards]
    unknowns = list(results) if options.show_unknowns else []

    with plt.rc_context({
        "font.family": ["Microsoft YaHei", "DejaVu Sans", "SimHei"],
        "axes.unicode_minus": False,
    }):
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
            if unknowns:
                axes.scatter(
                    [result.concentration for result in unknowns],
                    [result.mean_response for result in unknowns],
                    color="#CC79A7",
                    marker="D",
                    s=85,
                    edgecolors="white",
                    linewidths=0.7,
                    zorder=4,
                    label="Unknown samples",
                )
                for result in unknowns:
                    axes.annotate(
                        result.sample_id,
                        (result.concentration, result.mean_response),
                        xytext=(8, 8),
                        textcoords="offset points",
                        color="#8f3f73",
                        fontsize=9,
                    )

            sign = "+" if curve.intercept >= 0.0 else "-"
            r_squared_text = (
                "undefined" if curve.r_squared is None else f"{curve.r_squared:.4f}"
            )
            annotation = (
                f"y = {curve.slope:.4f}x {sign} {abs(curve.intercept):.4f}\n"
                f"R² = {r_squared_text}"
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
            axes.set_xlabel(_axis_label(options.x_label, options.x_unit))
            axes.set_ylabel(_axis_label(options.y_label, options.y_unit))
            layout_rect = (0.0, 0.0, 1.0, 1.0)
            if options.title:
                if options.title_position == "bottom":
                    figure.text(
                        0.5, 0.015, options.title, ha="center", va="bottom", fontsize=12
                    )
                    layout_rect = (0.0, 0.07, 1.0, 1.0)
                else:
                    axes.set_title(options.title, pad=12)
            axes.grid(True, linestyle="--", linewidth=0.7, alpha=0.35)
            axes.legend(loc="lower right")
            figure.tight_layout(rect=layout_rect)
            figure.savefig(destination, dpi=200, bbox_inches="tight", format="png")
        finally:
            plt.close(figure)
