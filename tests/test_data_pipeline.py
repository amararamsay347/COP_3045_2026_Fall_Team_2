"""Test dataset discovery and cleaning with small, self-contained CSVs."""

import csv
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest

from src.data_loading import find_dataset
from src.data_processing import clean_ibm, clean_paysim


PAYSIM_ROW = {
    "step": 23,
    "type": " transfer ",
    "amount": 10,
    "oldbalanceOrg": 40,
    "newbalanceOrig": 30,
    "oldbalanceDest": 5,
    "newbalanceDest": 15,
    "isFraud": 0,
}
IBM_ROW = {
    "Timestamp": "2022/09/01 13:45",
    "From Bank": 1,
    "To Bank": 1,
    "Amount Received": 10,
    "Receiving Currency": " us dollar ",
    "Amount Paid": 12,
    "Payment Currency": " euro ",
    "Payment Format": " ach ",
    "Is Laundering": 1,
}


def write_csv(path: Path, *rows: dict[str, object]) -> Path:
    """Write fixture rows with their original dataset headers."""
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_find_dataset_prefers_primary_path(tmp_path: Path) -> None:
    primary = write_csv(tmp_path / "primary.csv", PAYSIM_ROW)
    alternate = write_csv(tmp_path / "alternate.csv", PAYSIM_ROW)

    assert find_dataset(primary, alternate) == primary


def test_find_dataset_uses_fallback_path(tmp_path: Path) -> None:
    alternate = write_csv(tmp_path / "alternate.csv", IBM_ROW)

    assert find_dataset(tmp_path / "missing.csv", alternate) == alternate


def test_find_dataset_reports_both_missing_paths(tmp_path: Path) -> None:
    primary = tmp_path / "primary.csv"
    alternate = tmp_path / "alternate.csv"

    with pytest.raises(FileNotFoundError, match="Dataset not found") as error:
        find_dataset(primary, alternate)

    assert str(primary) in str(error.value)
    assert str(alternate) in str(error.value)


@pytest.mark.parametrize("clean", [clean_paysim, clean_ibm])
def test_cleaning_reports_a_missing_input(
    tmp_path: Path, clean: Callable[[Path], pd.DataFrame]
) -> None:
    path = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError, match="Dataset file not found") as error:
        clean(path)

    assert str(path) in str(error.value)


def test_clean_paysim_rolls_over_hour_at_step_24(tmp_path: Path) -> None:
    path = write_csv(
        tmp_path / "paysim.csv",
        PAYSIM_ROW,
        {**PAYSIM_ROW, "step": 24, "isFraud": 1},
        {**PAYSIM_ROW, "step": 25},
    )

    cleaned = clean_paysim(path)

    assert cleaned["hour"].tolist() == [23, 0, 1]
    assert cleaned["type"].tolist() == ["TRANSFER"] * 3
    assert cleaned["origin_balance_change"].tolist() == [-10] * 3
    assert cleaned["destination_balance_change"].tolist() == [10] * 3


def test_clean_ibm_parses_time_and_derives_same_bank(tmp_path: Path) -> None:
    path = write_csv(
        tmp_path / "ibm.csv",
        IBM_ROW,
        {**IBM_ROW, "Timestamp": "2022/09/01 00:05", "To Bank": 2},
    )

    cleaned = clean_ibm(path)

    assert cleaned["Timestamp"].tolist() == [
        pd.Timestamp("2022-09-01 13:45"),
        pd.Timestamp("2022-09-01 00:05"),
    ]
    assert cleaned["hour"].tolist() == [13, 0]
    assert cleaned["Same Bank"].tolist() == [True, False]
    assert cleaned["Receiving Currency"].tolist() == ["US DOLLAR"] * 2
    assert cleaned["Payment Currency"].tolist() == ["EURO"] * 2
    assert cleaned["Payment Format"].tolist() == ["ACH"] * 2


@pytest.mark.parametrize("bad_label", [None, 2], ids=["missing", "nonbinary"])
@pytest.mark.parametrize(
    ("clean", "row", "label_column"),
    [(clean_paysim, PAYSIM_ROW, "isFraud"), (clean_ibm, IBM_ROW, "Is Laundering")],
    ids=["paysim", "ibm"],
)
def test_cleaning_rejects_invalid_labels(
    tmp_path: Path,
    clean: Callable[[Path], pd.DataFrame],
    row: dict[str, object],
    label_column: str,
    bad_label: int | None,
) -> None:
    path = write_csv(tmp_path / "transactions.csv", {**row, label_column: bad_label})

    with pytest.raises(ValueError, match=rf"'{label_column}' must contain 0 or 1"):
        clean(path)


def test_clean_ibm_rejects_malformed_timestamp(tmp_path: Path) -> None:
    path = write_csv(tmp_path / "ibm.csv", {**IBM_ROW, "Timestamp": "not-a-timestamp"})

    with pytest.raises(ValueError, match="Invalid timestamps in IBM dataset"):
        clean_ibm(path)
