import argparse
import json
import tempfile
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import urlsplit

from .calibration import (
    CalibrationError,
    CalibrationCurve,
    UnknownResult,
    calculate_unknown_results,
    fit_calibration,
)
from .chemistry import ELEMENTS, MolarMass, calculate_molar_mass
from .data import DataValidationError, Measurement, _parse_number
from .plotting import PlotOptions
from .repetition import (
    SOLID_METHODS,
    RepeatedMeasurement,
    RepetitionAnalysis,
    TITRATION_PARAMETER_ORDER,
    analyze_repetition,
)
from .stats import SampleSummary, summarize_samples
from .workbook import write_analysis_workbook, write_repetition_workbook


PROTOTYPE_DIRECTORY = Path(__file__).resolve().parents[2] / "prototype"
MAX_REQUEST_BYTES = 2 * 1024 * 1024
MAX_MEASUREMENTS = 2000

AnalysisObjects = Tuple[
    List[Measurement], List[SampleSummary], CalibrationCurve, List[UnknownResult]
]


class ApiError(ValueError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _field_text(record: Dict[str, object], field: str, line: int) -> str:
    value = record.get(field, "")
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise DataValidationError(f"第 {line} 行：{field} 格式无效")
    return str(value).strip()


def _measurements_from_payload(payload: Dict[str, object]) -> List[Measurement]:
    records = payload.get("measurements")
    if not isinstance(records, list) or not records:
        raise DataValidationError("至少需要一条测量记录")
    if len(records) > MAX_MEASUREMENTS:
        raise DataValidationError(f"最多支持 {MAX_MEASUREMENTS} 条测量记录")

    measurements = []
    for index, record in enumerate(records):
        line = index + 1
        if not isinstance(record, dict):
            raise DataValidationError(f"第 {line} 行：测量记录格式无效")
        sample_id = record.get("sampleId")
        if not isinstance(sample_id, str) or not sample_id.strip():
            raise DataValidationError(f"第 {line} 行：sample_id 不能为空")
        sample_type = record.get("sampleType")
        if sample_type not in ("standard", "unknown"):
            raise DataValidationError(
                f"第 {line} 行：sample_type 必须为 standard 或 unknown"
            )
        concentration_text = _field_text(record, "concentration", line)
        if sample_type == "standard":
            concentration = _parse_number(
                concentration_text, "concentration", line
            )
        else:
            if concentration_text:
                raise DataValidationError(
                    f"第 {line} 行：unknown 样品的 concentration 必须留空"
                )
            concentration = None
        response = _parse_number(
            _field_text(record, "response", line), "response", line
        )
        measurements.append(
            Measurement(sample_id.strip(), sample_type, concentration, response)
        )
    return measurements


def _plot_text(
    options: Dict[str, object], field: str, default: str, maximum: int
) -> str:
    value = options.get(field, default)
    if not isinstance(value, str):
        raise DataValidationError(f"plot.{field} 必须是字符串")
    value = value.strip()
    if len(value) > maximum:
        raise DataValidationError(f"plot.{field} 最多支持 {maximum} 个字符")
    return value


def _plot_options_from_payload(payload: Dict[str, object]) -> PlotOptions:
    options = payload.get("plot", {})
    if not isinstance(options, dict):
        raise DataValidationError("plot 必须是对象")
    title_position = options.get("titlePosition", "top")
    if title_position not in ("top", "bottom"):
        raise DataValidationError("plot.titlePosition 必须为 top 或 bottom")
    show_unknowns = options.get("showUnknowns", False)
    if not isinstance(show_unknowns, bool):
        raise DataValidationError("plot.showUnknowns 必须为布尔值")
    return PlotOptions(
        title=_plot_text(options, "title", "Calibration curve", 120),
        title_position=title_position,
        show_unknowns=show_unknowns,
        x_label=_plot_text(options, "xLabel", "Concentration", 80),
        x_unit=_plot_text(options, "xUnit", "", 32),
        y_label=_plot_text(options, "yLabel", "Response", 80),
        y_unit=_plot_text(options, "yUnit", "", 32),
    )


def calculate_analysis(payload: Dict[str, object]) -> AnalysisObjects:
    measurements = _measurements_from_payload(payload)
    summaries = summarize_samples(measurements)
    curve = fit_calibration(measurements)
    results = calculate_unknown_results(summaries, curve)
    return measurements, summaries, curve, results


def _repetition_measurements_from_payload(
    payload: Dict[str, object], method: str
) -> List[RepeatedMeasurement]:
    records = payload.get("measurements")
    if not isinstance(records, list) or not records:
        raise DataValidationError("至少需要一条重复测量记录")
    if len(records) > MAX_MEASUREMENTS:
        raise DataValidationError(f"最多支持 {MAX_MEASUREMENTS} 条测量记录")

    measurements = []
    for index, record in enumerate(records):
        line = index + 1
        if not isinstance(record, dict):
            raise DataValidationError(f"第 {line} 行：测量记录格式无效")
        sample_id = record.get("sampleId")
        if not isinstance(sample_id, str) or not sample_id.strip():
            raise DataValidationError(f"第 {line} 行：样品编号不能为空")
        value = _parse_number(_field_text(record, "value", line), "测量值", line)
        mass = None
        if method in SOLID_METHODS:
            mass = _parse_number(
                _field_text(record, "mass", line), "称样质量", line
            )
        measurements.append(RepeatedMeasurement(sample_id.strip(), value, mass))
    return measurements


def calculate_repetition(payload: Dict[str, object]) -> RepetitionAnalysis:
    method = payload.get("method", "values")
    measurements = _repetition_measurements_from_payload(payload, method)
    unit = payload.get("unit", "")
    settings = payload.get("titration", {})
    if not isinstance(settings, dict):
        raise DataValidationError("titration 必须是对象")
    chemical_formula = settings.get("chemical_formula", "")
    if not isinstance(chemical_formula, str):
        raise DataValidationError("化学式必须是字符串")

    parameter_names = (
        TITRATION_PARAMETER_ORDER.get(method, ())
        if isinstance(method, str)
        else ()
    )
    parameters = {}
    for name in parameter_names:
        if name == "molar_mass" and chemical_formula.strip():
            continue
        if name not in settings:
            continue
        raw = settings[name]
        if isinstance(raw, bool) or not isinstance(raw, (str, int, float)):
            raise DataValidationError(f"滴定参数 {name} 必须是有限正数")
        try:
            parameters[name] = float(str(raw).strip())
        except ValueError:
            raise DataValidationError(f"滴定参数 {name} 必须是有限正数") from None
    return analyze_repetition(
        measurements, method, unit, parameters, chemical_formula
    )


def _measurement_json(measurement: Measurement) -> Dict[str, object]:
    return {
        "sampleId": measurement.sample_id,
        "sampleType": measurement.sample_type,
        "concentration": measurement.concentration,
        "response": measurement.response,
    }


def analysis_json(objects: AnalysisObjects) -> Dict[str, object]:
    measurements, summaries, curve, results = objects
    summary_by_id = {summary.sample_id: summary for summary in summaries}
    return {
        "measurements": [_measurement_json(item) for item in measurements],
        "summaries": [
            {
                "sampleId": summary.sample_id,
                "sampleType": summary.sample_type,
                "concentration": summary.concentration,
                "n": summary.n,
                "mean": summary.mean_response,
                "stddev": summary.stddev_response,
                "meanUncertainty": summary.mean_standard_uncertainty,
                "rsd": summary.rsd_percent,
            }
            for summary in summaries
        ],
        "curve": {
            "slope": curve.slope,
            "intercept": curve.intercept,
            "rSquared": curve.r_squared,
            "pointCount": curve.point_count,
            "residualStddev": curve.residual_stddev,
            "slopeUncertainty": curve.slope_standard_uncertainty,
            "interceptUncertainty": curve.intercept_standard_uncertainty,
            "covariance": curve.slope_intercept_covariance,
            "residualDegrees": curve.residual_degrees_of_freedom,
            "minimum": curve.min_concentration,
            "maximum": curve.max_concentration,
            "standards": [
                _measurement_json(item)
                for item in measurements
                if item.sample_type == "standard"
            ],
        },
        "results": [
            {
                "sampleId": result.sample_id,
                "sampleType": "unknown",
                "n": result.n,
                "mean": result.mean_response,
                "meanUncertainty": result.mean_standard_uncertainty,
                "concentration": result.concentration,
                "concentrationUncertainty": result.concentration_standard_uncertainty,
                "extrapolated": result.is_extrapolated,
                "budget": [
                    {
                        "component": item.component,
                        "value": item.value,
                        "uncertainty": item.standard_uncertainty,
                        "sensitivity": item.sensitivity_coefficient,
                        "contribution": item.variance_contribution,
                        "fraction": item.variance_fraction,
                    }
                    for item in result.budget
                ],
                "stddev": summary_by_id[result.sample_id].stddev_response,
                "rsd": summary_by_id[result.sample_id].rsd_percent,
            }
            for result in results
        ],
    }


def workbook_bytes(objects: AnalysisObjects, plot_options: PlotOptions) -> bytes:
    with tempfile.TemporaryDirectory(prefix="chemdatanalyzer-") as directory:
        output_path = Path(directory) / "analysis.xlsx"
        write_analysis_workbook(output_path, *objects, plot_options=plot_options)
        return output_path.read_bytes()


def _repeat_statistics_json(statistics) -> Dict[str, object]:
    return {
        "sampleId": statistics.sample_id,
        "n": statistics.n,
        "mean": statistics.mean,
        "sampleVariance": statistics.sample_variance,
        "stddev": statistics.stddev,
        "meanUncertainty": statistics.mean_standard_uncertainty,
        "rsd": statistics.rsd_percent,
        "reportedResult": statistics.reported_result,
        "warning": statistics.warning,
    }


def repetition_json(analysis: RepetitionAnalysis) -> Dict[str, object]:
    return {
        "method": analysis.method,
        "unit": analysis.unit,
        "chemicalFormula": analysis.chemical_formula,
        "measurementUnit": analysis.measurement_unit,
        "resultUnit": analysis.result_unit,
        "parameters": dict(analysis.parameters),
        "measurements": [
            {
                "sampleId": measurement.sample_id,
                "value": measurement.value,
                "mass": measurement.mass,
                "resultValue": result.value,
            }
            for measurement, result in zip(
                analysis.measurements, analysis.result_measurements
            )
        ],
        "summaries": [
            _repeat_statistics_json(item) for item in analysis.measurement_statistics
        ],
        "results": [_repeat_statistics_json(item) for item in analysis.results],
    }


def repetition_workbook_bytes(analysis: RepetitionAnalysis) -> bytes:
    with tempfile.TemporaryDirectory(prefix="chemdatanalyzer-repeat-") as directory:
        output_path = Path(directory) / "repetition_analysis.xlsx"
        write_repetition_workbook(output_path, analysis)
        return output_path.read_bytes()


def molar_mass_json(result: MolarMass) -> Dict[str, object]:
    return {
        "formula": result.formula,
        "molarMass": result.molar_mass,
        "components": [
            {
                "symbol": component.symbol,
                "name": component.name,
                "count": component.count,
                "atomicWeight": component.atomic_weight,
                "subtotal": component.subtotal,
            }
            for component in result.components
        ],
    }


class ChemDataAnalyzerRequestHandler(SimpleHTTPRequestHandler):
    def _send_bytes(
        self, status: int, content: bytes, content_type: str, filename: str = ""
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header(
                "Content-Disposition", f'attachment; filename="{filename}"'
            )
        self.end_headers()
        self.wfile.write(content)

    def _send_json(self, status: int, payload: Dict[str, object]) -> None:
        content = json.dumps(
            payload, ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
        self._send_bytes(status, content, "application/json; charset=utf-8")

    def _read_json(self) -> Dict[str, object]:
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0]
        if content_type.lower() != "application/json":
            raise ApiError(415, "请求必须使用 application/json")
        try:
            content_length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise ApiError(411, "请求必须包含有效的 Content-Length")
        if content_length < 0:
            raise ApiError(400, "Content-Length 无效")
        if content_length > MAX_REQUEST_BYTES:
            raise ApiError(413, "请求内容过大")
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            raise ApiError(400, "请求正文不是有效的 UTF-8 JSON")
        if not isinstance(payload, dict):
            raise ApiError(400, "JSON 顶层必须是对象")
        return payload

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path not in ("/api/analyze", "/api/export", "/api/molar-mass"):
            self._send_json(404, {"error": "未知 API 路径"})
            return
        try:
            payload = self._read_json()
            if path == "/api/molar-mass":
                result = calculate_molar_mass(payload.get("formula", ""))
                self._send_json(200, molar_mass_json(result))
                return
            mode = payload.get("mode", "calibration")
            if mode == "repeat":
                analysis = calculate_repetition(payload)
                if path == "/api/analyze":
                    self._send_json(200, repetition_json(analysis))
                else:
                    self._send_bytes(
                        200,
                        repetition_workbook_bytes(analysis),
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        "repetition_analysis.xlsx",
                    )
                return
            if mode != "calibration":
                raise DataValidationError("mode 必须为 calibration 或 repeat")
            objects = calculate_analysis(payload)
            plot_options = _plot_options_from_payload(payload)
            if path == "/api/analyze":
                self._send_json(200, analysis_json(objects))
            else:
                self._send_bytes(
                    200,
                    workbook_bytes(objects, plot_options),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "analysis.xlsx",
                )
        except ApiError as error:
            self._send_json(error.status, {"error": str(error)})
        except (DataValidationError, CalibrationError) as error:
            self._send_json(422, {"error": str(error)})

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/elements":
            self._send_json(
                200,
                {
                    "elements": [
                        {
                            "atomicNumber": element.atomic_number,
                            "symbol": element.symbol,
                            "name": element.name,
                            "atomicWeight": element.atomic_weight,
                            "isMassNumber": element.is_mass_number,
                            "period": element.period,
                            "group": element.group,
                        }
                        for element in ELEMENTS
                    ]
                },
            )
            return
        if path.startswith("/api/"):
            self._send_json(404, {"error": "未知 API 路径"})
            return
        super().do_GET()


def create_server(host: str = "127.0.0.1", port: int = 8765) -> HTTPServer:
    handler = partial(
        ChemDataAnalyzerRequestHandler, directory=str(PROTOTYPE_DIRECTORY)
    )
    return HTTPServer((host, port), handler)


def main() -> int:
    parser = argparse.ArgumentParser(description="启动 ChemDataAnalyzer 本地交互应用")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = create_server(args.host, args.port)
    host, port = server.server_address[:2]
    print(f"ChemDataAnalyzer 已启动：http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
