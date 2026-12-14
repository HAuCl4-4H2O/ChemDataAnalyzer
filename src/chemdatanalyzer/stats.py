import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from .data import DataValidationError, Measurement


@dataclass(frozen=True)
class SampleSummary:
    sample_id: str
    sample_type: str
    concentration: Optional[float]
    n: int
    mean_response: float
    stddev_response: Optional[float]
    mean_standard_uncertainty: Optional[float]
    rsd_percent: Optional[float]


def summarize_samples(measurements: Iterable[Measurement]) -> List[SampleSummary]:
    groups: Dict[str, List[Measurement]] = {}
    for measurement in measurements:
        group = groups.setdefault(measurement.sample_id, [])
        if group:
            first = group[0]
            if measurement.sample_type != first.sample_type:
                raise DataValidationError(
                    f"样品 {measurement.sample_id!r} 同时包含不同 sample_type"
                )
            if measurement.concentration != first.concentration:
                raise DataValidationError(
                    f"样品 {measurement.sample_id!r} 的 concentration 不一致"
                )
        group.append(measurement)

    summaries = []
    for sample_id, group in groups.items():
        responses = [measurement.response for measurement in group]
        n = len(responses)
        mean_response = math.fsum(responses) / n
        stddev_response = None
        mean_standard_uncertainty = None
        rsd_percent = None
        if n > 1:
            variance = math.fsum(
                (response - mean_response) ** 2 for response in responses
            ) / (n - 1)
            stddev_response = math.sqrt(variance)
            mean_standard_uncertainty = stddev_response / math.sqrt(n)
            if mean_response != 0.0:
                rsd_percent = stddev_response / abs(mean_response) * 100.0

        first = group[0]
        summaries.append(
            SampleSummary(
                sample_id=sample_id,
                sample_type=first.sample_type,
                concentration=first.concentration,
                n=n,
                mean_response=mean_response,
                stddev_response=stddev_response,
                mean_standard_uncertainty=mean_standard_uncertainty,
                rsd_percent=rsd_percent,
            )
        )
    return summaries
