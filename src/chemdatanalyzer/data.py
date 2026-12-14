import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Union


REQUIRED_FIELDS = ("sample_id", "sample_type", "concentration", "response")


class DataValidationError(ValueError):
    pass


@dataclass(frozen=True)
class Measurement:
    sample_id: str
    sample_type: str
    concentration: Optional[float]
    response: float


def _parse_number(raw_value: Optional[str], field: str, line_number: int) -> float:
    text = (raw_value or "").strip()
    if not text:
        raise DataValidationError(f"第 {line_number} 行：{field} 不能为空")
    try:
        value = float(text)
    except ValueError as exc:
        raise DataValidationError(
            f"第 {line_number} 行：{field} 必须是数值，实际为 {text!r}"
        ) from exc
    if not math.isfinite(value):
        raise DataValidationError(f"第 {line_number} 行：{field} 必须是有限数值")
    return value


def read_measurements(path: Union[str, Path]) -> List[Measurement]:
    measurements = []
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise DataValidationError("CSV 文件缺少表头")

        fieldnames = [(name or "").strip() for name in reader.fieldnames]
        if len(set(fieldnames)) != len(fieldnames):
            raise DataValidationError("CSV 表头包含重复字段")
        missing = [field for field in REQUIRED_FIELDS if field not in fieldnames]
        if missing:
            raise DataValidationError(f"CSV 缺少必需字段：{', '.join(missing)}")
        reader.fieldnames = fieldnames

        try:
            for row in reader:
                line_number = reader.line_num
                if None in row:
                    raise DataValidationError(f"第 {line_number} 行：列数超过表头")

                sample_id = (row.get("sample_id") or "").strip()
                if not sample_id:
                    raise DataValidationError(f"第 {line_number} 行：sample_id 不能为空")

                sample_type = (row.get("sample_type") or "").strip()
                if sample_type not in ("standard", "unknown"):
                    raise DataValidationError(
                        f"第 {line_number} 行：sample_type 必须为 standard 或 unknown"
                    )

                concentration_text = (row.get("concentration") or "").strip()
                if sample_type == "standard":
                    concentration = _parse_number(
                        concentration_text, "concentration", line_number
                    )
                else:
                    if concentration_text:
                        raise DataValidationError(
                            f"第 {line_number} 行：unknown 样品的 concentration 必须留空"
                        )
                    concentration = None

                response = _parse_number(row.get("response"), "response", line_number)
                measurements.append(
                    Measurement(sample_id, sample_type, concentration, response)
                )
        except csv.Error as exc:
            raise DataValidationError(f"CSV 格式错误：{exc}") from exc

    if not measurements:
        raise DataValidationError("CSV 文件没有测量记录")
    return measurements
