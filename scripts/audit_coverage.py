"""Print the coverage of a generated set: rows per NEX x VD band, ratio range and TPK rate.

generate_dataset.py prints the same report after every generation; this reads an existing file.

Usage:
    uv run python scripts/audit_coverage.py data/raw/encounters.parquet
"""

import argparse
from pathlib import Path

import pandas as pd

from ordem_tpk.dataset.coverage import coverage_report
from ordem_tpk.dataset.generate import DatasetRow


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dataset", type=Path)
    arguments = parser.parse_args(argv)
    rows: list[DatasetRow] = pd.read_parquet(arguments.dataset).to_dict("records")  # type: ignore[assignment]
    print(coverage_report(rows))


if __name__ == "__main__":
    main()
