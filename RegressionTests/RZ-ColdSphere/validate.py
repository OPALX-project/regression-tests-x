#!/usr/bin/env python3
"""Compare OPALX tracking rows with the independent SDDS reference."""
import argparse
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def read_stat(path):
    text = path.read_text()
    header, data = text.split("&data", 1)
    descriptor, body = data.split("&end", 1)
    if not re.search(r"no_row_counts\s*=\s*1", descriptor):
        raise ValueError(f"{path}: expected uncounted ASCII SDDS rows")
    columns = re.findall(r'&column\s+name\s*=\s*"?([^,"\s]+)', header)
    parameters = len(re.findall(r"&parameter\b", header))
    lines = [line for line in body.splitlines()
             if line.strip() and not line.lstrip().startswith("!")]
    rows = []
    for line in lines[parameters:]:
        values = list(map(float, line.split()))
        if len(values) != len(columns) or not all(map(math.isfinite, values)):
            raise ValueError(f"{path}: malformed or nonfinite SDDS row")
        rows.append(dict(zip(columns, values)))
    return rows


def validate(stat):
    actual = read_stat(stat)
    expected = read_stat(ROOT / "reference" / stat.name)
    if len(actual) != len(expected) or not expected:
        raise ValueError(f"Expected {len(expected)} samples, got {len(actual)}")
    errors = {}
    for got, ref in zip(actual, expected):
        for column, value in ref.items():
            if column.startswith("emit_") and ref["t"] < 0.5:
                continue
            residual = abs(got[column] - value)
            if column == "t":
                limit = 1e-12  # ns
            elif column == "numParticles":
                limit = 0
            elif column == "charge":
                limit = 1e-12 * abs(value)
            elif column.startswith("rms_"):
                limit = 5e-3 * abs(value) if value else 1e-12
            elif column.startswith("emit_"):
                limit = 7.5e-2 * abs(value)
            else:
                limit = 1e-10  # MeV or p/(mc)
            if residual > limit:
                raise ValueError(f"t={ref['t']:g} ns, {column}: got {got[column]:.15g}, "
                                 f"expected {value:.15g}, |error|={residual:.3g} > {limit:.3g}")
            if value and column.startswith(("rms_", "emit_")):
                errors[column] = max(errors.get(column, 0), residual / abs(value))
    print(f"{stat.stem}: {len(expected)} analytic sample(s) passed")
    for column, error in errors.items():
        print(f"  max {column} deviation: {100 * error:.4f}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stat", type=Path, required=True)
    args = parser.parse_args()
    try:
        validate(args.stat)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
