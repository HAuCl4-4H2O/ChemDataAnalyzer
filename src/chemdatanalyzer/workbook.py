from io import BytesIO
from pathlib import Path
from typing import Iterable, Sequence, Union

from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Font, PatternFill

from .calibration import CalibrationCurve, UnknownResult
from .data import Measurement
from .plotting import PlotOptions, plot_calibration
from .repetition import RepetitionAnalysis
from .stats import SampleSummary


SUMMARY_FIELDS = (
    "sample_id",
    "sample_type",
    "concentration",
    "n",
    "mean_response",
    "stddev_response",
    "mean_standard_uncertainty",
    "rsd_percent",
)
CALIBRATION_FIELDS = (
    "slope",
    "slope_standard_uncertainty",
    "intercept",
    "intercept_standard_uncertainty",
    "slope_intercept_covariance",
    "residual_stddev",
    "residual_degrees_of_freedom",
    "r_squared",
    "point_count",
    "min_concentration",
    "max_concentration",
    "equation",
)
RESULT_FIELDS = (
    "sample_id",
    "n",
    "mean_response",
    "mean_standard_uncertainty",
    "concentration",
    "concentration_standard_uncertainty",
    "reported_result",
    "is_extrapolated",
    "warning",
)
UNCERTAINTY_FIELDS = (
    "sample_id",
    "component",
    "value",
    "standard_uncertainty",
    "sensitivity_coefficient",
    "variance_contribution",
    "variance_fraction",
)


def _append_table(workbook, title, fields, rows: Iterable[Sequence[object]]) -> None:
    sheet = workbook.create_sheet(title)
    sheet.append(list(fields))
    for row in rows:
        sheet.append(list(row))

    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(horizontal="center")
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    for column in sheet.columns:
        width = max(
            len(str(cell.value)) if cell.value is not None else 0
            for cell in column
        )
        sheet.column_dimensions[column[0].column_letter].width = min(
            max(width + 2, 10), 42
        )
        for cell in column:
            if cell.data_type == "f":
                # User-provided identifiers must remain text, not Excel formulas.
                cell.data_type = "s"


def write_analysis_workbook(
    output_path: Union[str, Path],
    measurements: Iterable[Measurement],
    summaries: Iterable[SampleSummary],
    curve: CalibrationCurve,
    results: Iterable[UnknownResult],
    plot_options: PlotOptions = PlotOptions(),
) -> None:
    output_path = Path(output_path)
    results = list(results)
    workbook = Workbook()
    workbook.remove(workbook.active)
    workbook.properties.title = "ChemDataAnalyzer analysis"
    workbook.properties.subject = "± values are standard uncertainties"

    _append_table(
        workbook,
        "Summary",
        SUMMARY_FIELDS,
        (
            (
                summary.sample_id,
                summary.sample_type,
                summary.concentration,
                summary.n,
                summary.mean_response,
                summary.stddev_response,
                summary.mean_standard_uncertainty,
                summary.rsd_percent,
            )
            for summary in summaries
        ),
    )
    _append_table(
        workbook,
        "Calibration",
        CALIBRATION_FIELDS,
        [
            (
                curve.slope,
                curve.slope_standard_uncertainty,
                curve.intercept,
                curve.intercept_standard_uncertainty,
                curve.slope_intercept_covariance,
                curve.residual_stddev,
                curve.residual_degrees_of_freedom,
                curve.r_squared,
                curve.point_count,
                curve.min_concentration,
                curve.max_concentration,
                curve.equation,
            )
        ],
    )
    _append_table(
        workbook,
        "Results",
        RESULT_FIELDS,
        (
            (
                result.sample_id,
                result.n,
                result.mean_response,
                result.mean_standard_uncertainty,
                result.concentration,
                result.concentration_standard_uncertainty,
                result.reported_result,
                result.is_extrapolated,
                result.warning,
            )
            for result in results
        ),
    )
    _append_table(
        workbook,
        "Uncertainty",
        UNCERTAINTY_FIELDS,
        (
            (
                result.sample_id,
                contribution.component,
                contribution.value,
                contribution.standard_uncertainty,
                contribution.sensitivity_coefficient,
                contribution.variance_contribution,
                contribution.variance_fraction,
            )
            for result in results
            for contribution in result.budget
        ),
    )

    plot_buffer = BytesIO()
    try:
        plot_calibration(
            measurements, curve, plot_buffer, results=results, options=plot_options
        )
        plot_buffer.seek(0)
        image = Image(plot_buffer)
        image.width = 1000
        image.height = 600
        plot_sheet = workbook.create_sheet("Plot")
        plot_sheet.sheet_view.showGridLines = False
        plot_sheet.sheet_view.zoomScale = 60
        plot_sheet.add_image(image, "A1")
        workbook.active = workbook.sheetnames.index("Plot")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(output_path)
    finally:
        plot_buffer.close()


REPEAT_STATISTIC_FIELDS = (
    "sample_id",
    "n",
    "mean",
    "sample_variance",
    "stddev",
    "mean_standard_uncertainty",
    "rsd_percent",
)
PARAMETER_UNITS = {
    "analyte_volume": "mL",
    "titrant_concentration": "mol/L",
    "excess_concentration": "mol/L",
    "excess_volume": "mL",
    "molar_mass": "g/mol",
}


def write_repetition_workbook(
    output_path: Union[str, Path], analysis: RepetitionAnalysis
) -> None:
    output_path = Path(output_path)
    workbook = Workbook()
    workbook.remove(workbook.active)
    workbook.properties.title = "ChemDataAnalyzer repeated measurements"
    workbook.properties.subject = "± values are one-fold standard uncertainties"

    _append_table(
        workbook,
        "Measurements",
        (
            "record_number",
            "sample_id",
            "measured_value",
            "measured_unit",
            "result_value",
            "result_unit",
            "sample_mass",
            "sample_mass_unit",
        ),
        (
            (
                index,
                measurement.sample_id,
                measurement.value,
                analysis.measurement_unit,
                result.value,
                analysis.result_unit,
                measurement.mass,
                "g" if measurement.mass is not None else "",
            )
            for index, (measurement, result) in enumerate(
                zip(analysis.measurements, analysis.result_measurements), start=1
            )
        ),
    )

    for title, statistics, unit in (
        ("Summary", analysis.measurement_statistics, analysis.measurement_unit),
        ("Results", analysis.results, analysis.result_unit),
    ):
        fields = REPEAT_STATISTIC_FIELDS
        rows = [
            (
                item.sample_id,
                item.n,
                item.mean,
                item.sample_variance,
                item.stddev,
                item.mean_standard_uncertainty,
                item.rsd_percent,
            )
            for item in statistics
        ]
        if title == "Results":
            fields += ("unit", "reported_result", "warning")
            rows = [
                row + (unit, item.reported_result, item.warning)
                for row, item in zip(rows, statistics)
            ]
        else:
            fields += ("unit",)
            rows = [row + (unit,) for row in rows]
        _append_table(workbook, title, fields, rows)

    formula = {
        "values": "mean ± u(mean), where u(mean) = s / sqrt(n)",
        "direct": "c(A) = (a/b) * c(T) * V(T) / V(A)",
        "back": (
            "c(A) = (a/b1) * [c(B)V(B) - (b2/t)c(T)V(T)] / V(A)"
        ),
        "solid": (
            "w(A) / % = (a/b) * c(T) * V(T) * M(A) * 100 / "
            "(1000 * m(sample))"
        ),
        "standardize": (
            "c(T) = (b/a) * m(S) * 1000 / (M(S) * V(T))"
        ),
    }[analysis.method]
    settings_rows = [
        ("method", analysis.method, ""),
        ("formula", formula, ""),
        ("uncertainty_scope", "repeated measured values only", ""),
    ]
    if analysis.method == "values":
        settings_rows.append(("measured_value_unit", analysis.unit, ""))
    if analysis.chemical_formula:
        settings_rows.append(("chemical_formula", analysis.chemical_formula, ""))
    settings_rows.extend(
        (name, value, PARAMETER_UNITS.get(name, ""))
        for name, value in analysis.parameters
    )
    _append_table(
        workbook,
        "Settings",
        ("item", "value", "unit"),
        settings_rows,
    )
    workbook.active = workbook.sheetnames.index("Results")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
