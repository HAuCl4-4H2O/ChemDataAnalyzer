import math
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple

from .data import Measurement
from .stats import SampleSummary


DEFAULT_SLOPE_TOLERANCE = 1e-12


class CalibrationError(ValueError):
    pass


@dataclass(frozen=True)
class CalibrationCurve:
    slope: float
    intercept: float
    r_squared: Optional[float]
    point_count: int
    min_concentration: float
    max_concentration: float
    residual_stddev: Optional[float]
    slope_standard_uncertainty: Optional[float]
    intercept_standard_uncertainty: Optional[float]
    slope_intercept_covariance: Optional[float]

    @property
    def equation(self) -> str:
        sign = "+" if self.intercept >= 0.0 else "-"
        return f"y = {self.slope:.12g}x {sign} {abs(self.intercept):.12g}"

    @property
    def residual_degrees_of_freedom(self) -> int:
        return self.point_count - 2


@dataclass(frozen=True)
class UncertaintyContribution:
    component: str
    value: Optional[float]
    standard_uncertainty: Optional[float]
    sensitivity_coefficient: Optional[float]
    variance_contribution: float
    variance_fraction: Optional[float]


@dataclass(frozen=True)
class UnknownResult:
    sample_id: str
    n: int
    mean_response: float
    mean_standard_uncertainty: Optional[float]
    concentration: float
    concentration_standard_uncertainty: Optional[float]
    is_extrapolated: bool
    budget: Tuple[UncertaintyContribution, ...]

    @property
    def reported_result(self) -> str:
        if self.concentration_standard_uncertainty is None:
            return f"{self.concentration:.12g}"
        return (
            f"{self.concentration:.12g} ± "
            f"{self.concentration_standard_uncertainty:.12g}"
        )

    @property
    def warning(self) -> str:
        warnings = []
        if self.is_extrapolated:
            warnings.append("extrapolated outside calibration range")
        if self.concentration_standard_uncertainty is None:
            warnings.append(
                "standard uncertainty undefined; requires unknown n >= 2 "
                "and at least three standard points"
            )
        return "; ".join(warnings)


def fit_calibration(measurements: Iterable[Measurement]) -> CalibrationCurve:
    standards = [
        measurement for measurement in measurements
        if measurement.sample_type == "standard"
    ]
    if not standards:
        raise CalibrationError("没有可用于拟合的 standard 测量记录")
    if any(measurement.concentration is None for measurement in standards):
        raise CalibrationError("standard 测量记录缺少 concentration")

    concentrations = [float(measurement.concentration) for measurement in standards]
    responses = [measurement.response for measurement in standards]
    if len(set(concentrations)) < 2:
        raise CalibrationError("至少需要两个不同的标准浓度才能拟合")

    point_count = len(standards)
    mean_x = math.fsum(concentrations) / point_count
    mean_y = math.fsum(responses) / point_count
    ss_xx = math.fsum((x - mean_x) ** 2 for x in concentrations)
    if ss_xx == 0.0:
        raise CalibrationError("标准浓度过于接近，无法稳定拟合")
    ss_xy = math.fsum(
        (x - mean_x) * (y - mean_y)
        for x, y in zip(concentrations, responses)
    )

    slope = ss_xy / ss_xx
    intercept = mean_y - slope * mean_x
    ss_residual = math.fsum(
        (y - (slope * x + intercept)) ** 2
        for x, y in zip(concentrations, responses)
    )
    ss_total = math.fsum((y - mean_y) ** 2 for y in responses)
    r_squared = None if ss_total == 0.0 else 1.0 - ss_residual / ss_total

    residual_stddev = None
    slope_standard_uncertainty = None
    intercept_standard_uncertainty = None
    slope_intercept_covariance = None
    if point_count > 2:
        residual_variance = ss_residual / (point_count - 2)
        residual_stddev = math.sqrt(residual_variance)
        slope_standard_uncertainty = math.sqrt(residual_variance / ss_xx)
        intercept_standard_uncertainty = math.sqrt(
            residual_variance * (1.0 / point_count + mean_x ** 2 / ss_xx)
        )
        slope_intercept_covariance = -mean_x * residual_variance / ss_xx
        if slope_intercept_covariance == 0.0:
            slope_intercept_covariance = 0.0

    return CalibrationCurve(
        slope=slope,
        intercept=intercept,
        r_squared=r_squared,
        point_count=point_count,
        min_concentration=min(concentrations),
        max_concentration=max(concentrations),
        residual_stddev=residual_stddev,
        slope_standard_uncertainty=slope_standard_uncertainty,
        intercept_standard_uncertainty=intercept_standard_uncertainty,
        slope_intercept_covariance=slope_intercept_covariance,
    )


def _combine_concentration_uncertainty(
    summary: SampleSummary,
    curve: CalibrationCurve,
    concentration: float,
) -> Tuple[Optional[float], Tuple[UncertaintyContribution, ...]]:
    calibration_terms = (
        curve.slope_standard_uncertainty,
        curve.intercept_standard_uncertainty,
        curve.slope_intercept_covariance,
    )
    if summary.mean_standard_uncertainty is None or any(
        value is None for value in calibration_terms
    ):
        return None, ()

    response_sensitivity = 1.0 / curve.slope
    slope_sensitivity = -concentration / curve.slope
    intercept_sensitivity = -1.0 / curve.slope
    response_variance = (
        response_sensitivity * summary.mean_standard_uncertainty
    ) ** 2
    slope_variance = (
        slope_sensitivity * curve.slope_standard_uncertainty
    ) ** 2
    intercept_variance = (
        intercept_sensitivity * curve.intercept_standard_uncertainty
    ) ** 2
    covariance_variance = (
        2.0
        * slope_sensitivity
        * intercept_sensitivity
        * curve.slope_intercept_covariance
    )
    variance_terms = (
        response_variance,
        slope_variance,
        intercept_variance,
        covariance_variance,
    )
    total_variance = math.fsum(variance_terms)
    if total_variance < 0.0:
        scale = math.fsum(abs(value) for value in variance_terms)
        if not math.isclose(
            total_variance, 0.0, rel_tol=0.0, abs_tol=1e-15 * scale
        ):
            raise CalibrationError("不确定度合成出现负方差，请检查协方差数据")
        total_variance = 0.0

    components = (
        (
            "unknown_mean_response",
            summary.mean_response,
            summary.mean_standard_uncertainty,
            response_sensitivity,
            response_variance,
        ),
        (
            "calibration_slope",
            curve.slope,
            curve.slope_standard_uncertainty,
            slope_sensitivity,
            slope_variance,
        ),
        (
            "calibration_intercept",
            curve.intercept,
            curve.intercept_standard_uncertainty,
            intercept_sensitivity,
            intercept_variance,
        ),
        (
            "slope_intercept_covariance",
            curve.slope_intercept_covariance,
            None,
            None,
            covariance_variance,
        ),
    )
    budget = tuple(
        UncertaintyContribution(
            component=component,
            value=value,
            standard_uncertainty=standard_uncertainty,
            sensitivity_coefficient=sensitivity_coefficient,
            variance_contribution=variance_contribution,
            variance_fraction=(
                variance_contribution / total_variance
                if total_variance > 0.0
                else None
            ),
        )
        for component, value, standard_uncertainty, sensitivity_coefficient, variance_contribution
        in components
    )
    return math.sqrt(total_variance), budget


def calculate_unknown_results(
    summaries: Iterable[SampleSummary],
    curve: CalibrationCurve,
    slope_tolerance: float = DEFAULT_SLOPE_TOLERANCE,
) -> List[UnknownResult]:
    unknowns = [summary for summary in summaries if summary.sample_type == "unknown"]
    if not unknowns:
        return []
    if math.isclose(curve.slope, 0.0, rel_tol=0.0, abs_tol=slope_tolerance):
        raise CalibrationError(
            f"校准曲线斜率为零或接近零，无法可靠反算浓度"
            f"（绝对容差 {slope_tolerance:g}）"
        )

    results = []
    for summary in unknowns:
        concentration = (summary.mean_response - curve.intercept) / curve.slope
        concentration_standard_uncertainty, budget = _combine_concentration_uncertainty(
            summary, curve, concentration
        )
        below_minimum = concentration < curve.min_concentration and not math.isclose(
            concentration, curve.min_concentration, rel_tol=1e-12, abs_tol=1e-12
        )
        above_maximum = concentration > curve.max_concentration and not math.isclose(
            concentration, curve.max_concentration, rel_tol=1e-12, abs_tol=1e-12
        )
        results.append(
            UnknownResult(
                sample_id=summary.sample_id,
                n=summary.n,
                mean_response=summary.mean_response,
                mean_standard_uncertainty=summary.mean_standard_uncertainty,
                concentration=concentration,
                concentration_standard_uncertainty=concentration_standard_uncertainty,
                is_extrapolated=below_minimum or above_maximum,
                budget=budget,
            )
        )
    return results
