"""Test amount and category summaries using small, hand-checkable DataFrames."""

import pandas as pd
import pytest

from src.summary_statistics import compute_summary_statistics, summarize_category


def test_compute_summary_statistics_counts_and_values_by_label() -> None:
    df = pd.DataFrame(
        {
            "amount": [10.0, 20.0, 30.0, 100.0],
            "isFraud": [0, 0, 0, 1],
        }
    )

    summary = compute_summary_statistics(df, "amount", label_column="isFraud")
    legit = summary.loc[summary["isFraud"] == 0].iloc[0]
    fraud = summary.loc[summary["isFraud"] == 1].iloc[0]

    assert legit["total_rows"] == 3
    assert legit["count"] == 3
    assert legit["mean"] == pytest.approx(20.0)
    assert legit["median"] == pytest.approx(20.0)
    assert legit["minimum"] == 10.0
    assert legit["maximum"] == 30.0
    assert legit["percentile_25"] == pytest.approx(15.0)
    assert legit["percentile_75"] == pytest.approx(25.0)
    assert legit["interquartile_range"] == pytest.approx(10.0)
    assert legit["missing_count"] == 0
    assert fraud["total_rows"] == 1
    assert fraud["maximum"] == 100.0


def test_compute_summary_statistics_groups_by_currency_and_label() -> None:
    df = pd.DataFrame(
        {
            "Amount Paid": [1.0, 3.0, 5.0, 7.0],
            "Payment Currency": ["USD", "USD", "EUR", "USD"],
            "Is Laundering": [0, 0, 0, 1],
        }
    )

    summary = compute_summary_statistics(df, "Amount Paid", "Payment Currency")

    assert len(summary) == 3
    usd_clean = summary[
        (summary["Payment Currency"] == "USD") & (summary["Is Laundering"] == 0)
    ].iloc[0]
    assert usd_clean["total_rows"] == 2
    assert usd_clean["mean"] == pytest.approx(2.0)


def test_compute_summary_statistics_single_row_group_has_no_std() -> None:
    df = pd.DataFrame({"amount": [42.0], "Is Laundering": [1]})

    row = compute_summary_statistics(df, "amount").iloc[0]

    assert row["total_rows"] == 1
    assert pd.isna(row["std"])
    assert row["mean"] == row["median"] == row["minimum"] == row["maximum"] == 42.0
    assert row["percentile_99"] == 42.0
    assert row["interquartile_range"] == 0.0


def test_compute_summary_statistics_counts_zero_and_missing_amounts() -> None:
    df = pd.DataFrame(
        {
            "amount": [0.0, 0.0, 5.0, None],
            "Is Laundering": [0, 0, 0, 0],
        }
    )

    row = compute_summary_statistics(df, "amount").iloc[0]

    assert row["total_rows"] == 4
    assert row["count"] == 3
    assert row["missing_count"] == 1
    assert row["zero_count"] == 2
    assert row["minimum"] == 0.0


def test_compute_summary_statistics_all_zero_amounts() -> None:
    df = pd.DataFrame({"amount": [0, 0, 0], "Is Laundering": [0, 0, 0]})

    row = compute_summary_statistics(df, "amount").iloc[0]

    assert row["zero_count"] == 3
    assert row["mean"] == 0
    assert row["std"] == 0
    assert row["interquartile_range"] == 0


def test_compute_summary_statistics_reports_all_missing_columns() -> None:
    df = pd.DataFrame({"amount": [1.0]})

    with pytest.raises(ValueError, match="Is Laundering"):
        compute_summary_statistics(df, "amount")
    with pytest.raises(ValueError, match="Missing required columns: .*nope"):
        compute_summary_statistics(df, "nope", label_column="also_nope")


def test_compute_summary_statistics_requires_currency_column_when_given() -> None:
    df = pd.DataFrame({"amount": [1.0], "Is Laundering": [0]})

    with pytest.raises(ValueError, match="Currency"):
        compute_summary_statistics(df, "amount", "Currency")


def test_compute_summary_statistics_rejects_non_numeric_amounts() -> None:
    df = pd.DataFrame({"amount": ["10", "20"], "Is Laundering": [0, 1]})

    with pytest.raises(ValueError, match="must contain numeric values"):
        compute_summary_statistics(df, "amount")


def test_summarize_category_counts_percent_and_rate() -> None:
    df = pd.DataFrame(
        {
            "type": ["A", "A", "A", "B"],
            "isFraud": [0, 1, 0, 0],
        }
    )

    summary = summarize_category(df, "type", "isFraud").set_index("type")

    assert list(summary.columns) == [
        "not_suspicious",
        "suspicious",
        "total",
        "percent",
        "suspicious_rate",
    ]
    assert summary.loc["A", "not_suspicious"] == 2
    assert summary.loc["A", "suspicious"] == 1
    assert summary.loc["A", "total"] == 3
    assert summary.loc["A", "percent"] == pytest.approx(75.0)
    assert summary.loc["A", "suspicious_rate"] == pytest.approx(100 / 3)
    assert summary.loc["B", "suspicious_rate"] == 0
    assert summary["percent"].sum() == pytest.approx(100.0)


def test_summarize_category_single_row_group() -> None:
    df = pd.DataFrame({"type": ["A", "A", "B"], "isFraud": [0, 0, 1]})

    summary = summarize_category(df, "type", "isFraud").set_index("type")

    assert summary.loc["B", "total"] == 1
    assert summary.loc["B", "suspicious_rate"] == 100.0
    assert summary.loc["B", "percent"] == pytest.approx(100 / 3)


def test_summarize_category_fills_missing_label_class_with_zero() -> None:
    df = pd.DataFrame({"type": ["A", "B"], "isFraud": [0, 0]})

    summary = summarize_category(df, "type", "isFraud")

    assert summary["suspicious"].tolist() == [0, 0]
    assert summary["suspicious_rate"].tolist() == [0, 0]


def test_summarize_category_labels_missing_categories() -> None:
    df = pd.DataFrame({"type": ["A", None], "isFraud": [0, 1]})

    summary = summarize_category(df, "type", "isFraud").set_index("type")

    assert summary.loc["(Missing)", "suspicious"] == 1
    assert summary.loc["A", "total"] == 1


def test_summarize_category_rejects_missing_columns() -> None:
    df = pd.DataFrame({"type": ["A"], "isFraud": [0]})

    with pytest.raises(ValueError, match="Missing required columns: nope"):
        summarize_category(df, "nope", "isFraud")
    with pytest.raises(ValueError, match="Missing required columns: nope"):
        summarize_category(df, "type", "nope")


@pytest.mark.parametrize("bad_labels", [[0, 2], [0, -1], [0.5, 1.0], ["0", "1"]])
def test_summarize_category_rejects_invalid_labels(bad_labels: list) -> None:
    df = pd.DataFrame({"type": ["A", "B"], "isFraud": bad_labels})

    with pytest.raises(ValueError, match="must contain only 0 or 1"):
        summarize_category(df, "type", "isFraud")


def test_summarize_category_rejects_missing_labels() -> None:
    df = pd.DataFrame({"type": ["A", "B"], "isFraud": [0, None]})

    with pytest.raises(ValueError, match="must contain only 0 or 1"):
        summarize_category(df, "type", "isFraud")
