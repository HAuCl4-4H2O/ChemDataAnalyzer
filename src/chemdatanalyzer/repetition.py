import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

from .chemistry import calculate_molar_mass
from .data import DataValidationError


REPETITION_METHODS = ("values", "direct", "back", "solid", "standardize")
TITRATION_METHODS = ("direct", "back", "solid", "standardize")
SOLID_METHODS = ("solid", "standardize")
TITRATION_PARAMETER_ORDER = {
    "direct": (
        "analyte_volume",
        "titrant_concentration",
        "analyte_coefficient",
        "titrant_coefficient",
    ),
    "back": (
        "analyte_volume",
        "titrant_concentration",
        "excess_concentration",
        "excess_volume",
        "analyte_coefficient",
        "excess_primary_coefficient",
        "excess_back_coefficient",
        "titrant_coefficient",
    ),
    "solid": (
        "molar_mass",
        "titrant_concentration",
        "analyte_coefficient",
        "titrant_coefficient",
    ),
    "standardize": (
        "molar_mass",
        "analyte_coefficient",
        "titrant_coefficient",
    ),
}


@dataclass(frozen=True)
class RepeatedMeasurement:
    sample_id: str
    value: float
    mass: Optional[float] = None


@dataclass(frozen=True)
class RepeatStatistics:
    sample_id: str
    n: int
    mean: float
    sample_variance: Optional[float]
    stddev: Optional[float]
    mean_standard_uncertainty: Optional[float]
    rsd_percent: Optional[float]

    @property
    def reported_result(self) -> str:
        if self.mean_standard_uncertainty is None:
            return f"{self.mean:.12g}"
        return f"{self.mean:.12g} ± {self.mean_standard_uncertainty:.12g}"

    @property
    def warning(self) -> str:
        if self.n < 2:
            return "standard uncertainty undefined; requires n >= 2"
        if self.rsd_percent is None:
            return "RSD undefined because the mean is zero"
        return ""


@dataclass(frozen=True)
class RepetitionAnalysis:
    method: str
    unit: str
    measurements: Tuple[RepeatedMeasurement, ...]
    measurement_statistics: Tuple[RepeatStatistics, ...]
    result_measurements: Tuple[RepeatedMeasurement, ...]
    results: Tuple[RepeatStatistics, ...]
    parameters: Tuple[Tuple[str, float], ...]
    chemical_formula: str = ""

    @property
    def measurement_unit(self) -> str:
        return "mL" if self.method in TITRATION_METHODS else self.unit

    @property
    def result_unit(self) -> str:
        if self.method == "solid":
            return "%"
        if self.method in TITRATION_METHODS:
            return "mol/L"
        return self.unit


def summarize_repeated_values(
    measurements: Iterable[RepeatedMeasurement],
) -> List[RepeatStatistics]:
    groups: Dict[str, List[float]] = {}
    for measurement in measurements:
        groups.setdefault(measurement.sample_id, []).append(measurement.value)

    summaries = []
    for sample_id, values in groups.items():
        n = len(values)
        mean = math.fsum(values) / n
        variance = None
        stddev = None
        mean_uncertainty = None
        rsd = None
        if n > 1:
            if all(value == values[0] for value in values):
                mean = values[0]
                variance = 0.0
                stddev = 0.0
                mean_uncertainty = 0.0
            else:
                variance = math.fsum((value - mean) ** 2 for value in values) / (n - 1)
                stddev = math.sqrt(variance)
                mean_uncertainty = stddev / math.sqrt(n)
            if mean != 0.0:
                rsd = stddev / abs(mean) * 100.0
        summaries.append(
            RepeatStatistics(
                sample_id=sample_id,
                n=n,
                mean=mean,
                sample_variance=variance,
                stddev=stddev,
                mean_standard_uncertainty=mean_uncertainty,
                rsd_percent=rsd,
            )
        )
    return summaries


def _titration_parameters(
    method: str, parameters: Optional[Mapping[str, object]]
) -> Tuple[Tuple[str, float], ...]:
    supplied = parameters or {}
    validated = []
    for field in TITRATION_PARAMETER_ORDER[method]:
        value = supplied.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise DataValidationError(f"滴定参数 {field} 必须是有限正数")
        value = float(value)
        if not math.isfinite(value) or value <= 0.0:
            raise DataValidationError(f"滴定参数 {field} 必须是有限正数")
        validated.append((field, value))
    return tuple(validated)


def _direct_concentration(volume: float, parameters: Mapping[str, float]) -> float:
    stoichiometry = parameters["analyte_coefficient"] / parameters["titrant_coefficient"]
    return (
        stoichiometry
        * parameters["titrant_concentration"]
        * volume
        / parameters["analyte_volume"]
    )


def _back_concentration(volume: float, parameters: Mapping[str, float]) -> float:
    initial_excess = parameters["excess_concentration"] * parameters["excess_volume"]
    remaining_excess = (
        parameters["excess_back_coefficient"]
        / parameters["titrant_coefficient"]
        * parameters["titrant_concentration"]
        * volume
    )
    consumed_excess = initial_excess - remaining_excess
    if consumed_excess < 0.0:
        rounding_tolerance = 1e-12 * max(
            abs(initial_excess), abs(remaining_excess)
        )
        if consumed_excess < -rounding_tolerance:
            raise DataValidationError("返滴定体积过大：计算的过量试剂消耗量为负")
        consumed_excess = 0.0
    return (
        parameters["analyte_coefficient"]
        / parameters["excess_primary_coefficient"]
        * consumed_excess
        / parameters["analyte_volume"]
    )


def _solid_mass_fraction(
    volume: float, mass: float, parameters: Mapping[str, float]
) -> float:
    analyte_amount = (
        parameters["analyte_coefficient"]
        / parameters["titrant_coefficient"]
        * parameters["titrant_concentration"]
        * volume
        / 1000.0
    )
    analyte_mass = analyte_amount * parameters["molar_mass"]
    return analyte_mass / mass * 100.0


def _standardized_titrant_concentration(
    volume: float, mass: float, parameters: Mapping[str, float]
) -> float:
    solid_amount = mass / parameters["molar_mass"]
    titrant_amount = (
        parameters["titrant_coefficient"]
        / parameters["analyte_coefficient"]
        * solid_amount
    )
    return titrant_amount * 1000.0 / volume


def analyze_repetition(
    measurements: Iterable[RepeatedMeasurement],
    method: str = "values",
    unit: str = "",
    parameters: Optional[Mapping[str, object]] = None,
    chemical_formula: str = "",
) -> RepetitionAnalysis:
    if method not in REPETITION_METHODS:
        raise DataValidationError(
            "重复测量方法必须为 values、direct、back、solid 或 standardize"
        )
    if not isinstance(unit, str) or len(unit.strip()) > 32:
        raise DataValidationError("测量值单位必须是不超过 32 个字符的字符串")
    if not isinstance(chemical_formula, str):
        raise DataValidationError("化学式必须是字符串")
    chemical_formula = chemical_formula.strip()
    if method in SOLID_METHODS:
        if not chemical_formula:
            raise DataValidationError("固体称量滴定必须提供固体化学式")
        molar_mass = calculate_molar_mass(chemical_formula)
        chemical_formula = molar_mass.formula
        supplied_parameters = dict(parameters or {})
        supplied_parameters["molar_mass"] = molar_mass.molar_mass
        parameters = supplied_parameters
    else:
        chemical_formula = ""

    normalized = []
    for index, measurement in enumerate(measurements):
        line = index + 1
        sample_id = measurement.sample_id.strip()
        if not sample_id:
            raise DataValidationError(f"第 {line} 行：样品编号不能为空")
        value = float(measurement.value)
        if not math.isfinite(value):
            raise DataValidationError(f"第 {line} 行：测量值必须是有限数值")
        if method in TITRATION_METHODS and value <= 0.0:
            raise DataValidationError(f"第 {line} 行：滴定体积必须大于零")
        mass = measurement.mass
        if method in SOLID_METHODS:
            if mass is None:
                raise DataValidationError(f"第 {line} 行：称样质量不能为空")
            mass = float(mass)
            if not math.isfinite(mass) or mass <= 0.0:
                raise DataValidationError(f"第 {line} 行：称样质量必须是有限正数")
        else:
            mass = None
        normalized.append(RepeatedMeasurement(sample_id, value, mass))
    if not normalized:
        raise DataValidationError("至少需要一条重复测量记录")

    if method == "values":
        validated_parameters: Tuple[Tuple[str, float], ...] = ()
        result_measurements = normalized
    else:
        validated_parameters = _titration_parameters(method, parameters)
        values = dict(validated_parameters)
        result_measurements = []
        for index, measurement in enumerate(normalized):
            try:
                if method == "direct":
                    result = _direct_concentration(measurement.value, values)
                elif method == "back":
                    result = _back_concentration(measurement.value, values)
                elif method == "solid":
                    result = _solid_mass_fraction(
                        measurement.value, measurement.mass, values
                    )
                else:
                    result = _standardized_titrant_concentration(
                        measurement.value, measurement.mass, values
                    )
                if not math.isfinite(result):
                    raise DataValidationError("换算结果超出有限数值范围")
            except DataValidationError as error:
                raise DataValidationError(f"第 {index + 1} 行：{error}") from None
            result_measurements.append(
                RepeatedMeasurement(measurement.sample_id, result)
            )

    try:
        measurement_statistics = tuple(summarize_repeated_values(normalized))
        result_statistics = tuple(summarize_repeated_values(result_measurements))
    except OverflowError:
        raise DataValidationError(
            "统计结果超出有限数值范围，请缩放测量值后重试"
        ) from None

    return RepetitionAnalysis(
        method=method,
        unit=unit.strip(),
        measurements=tuple(normalized),
        measurement_statistics=measurement_statistics,
        result_measurements=tuple(result_measurements),
        results=result_statistics,
        parameters=validated_parameters,
        chemical_formula=chemical_formula,
    )
