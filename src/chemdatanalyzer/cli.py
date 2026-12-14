import argparse
import csv
import sys
from pathlib import Path
from typing import Iterable, Optional, Sequence, TextIO

from .calibration import CalibrationError, calculate_unknown_results, fit_calibration
from .data import DataValidationError, read_measurements
from .stats import SampleSummary, summarize_samples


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


def write_summary_csv(summaries: Iterable[SampleSummary], destination: TextIO) -> None:
    writer = csv.writer(destination, lineterminator="\n")
    writer.writerow(SUMMARY_FIELDS)
    for summary in summaries:
        writer.writerow(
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
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chemdatanalyzer",
        description="分析重复测量、拟合校准曲线并计算未知样品浓度。",
    )
    parser.add_argument("input", help="输入 CSV 文件")
    parser.add_argument(
        "-o",
        "--output",
        help="完整分析的 XLSX 输出路径；省略时在终端输出统计摘要",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else None
    if output_path and input_path.resolve() == output_path.resolve():
        print("错误：输出文件不能覆盖输入 CSV", file=sys.stderr)
        return 1
    if output_path and output_path.suffix.lower() != ".xlsx":
        print("错误：完整分析输出必须使用 .xlsx 扩展名", file=sys.stderr)
        return 1

    try:
        measurements = read_measurements(input_path)
        summaries = summarize_samples(measurements)
        if output_path:
            curve = fit_calibration(measurements)
            results = calculate_unknown_results(summaries, curve)
            from .workbook import write_analysis_workbook

            write_analysis_workbook(
                output_path, measurements, summaries, curve, results
            )
            print(f"完整分析工作簿已写入 {output_path}")
        else:
            write_summary_csv(summaries, sys.stdout)
    except (OSError, UnicodeError, DataValidationError, CalibrationError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0
