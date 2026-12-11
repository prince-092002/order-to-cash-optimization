"""Offline checks on the saved extract (data/la_invoices.csv). Each number is recomputed in pandas, apart from the SQL."""
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyse  # noqa: E402

# "meta" exempts these from the main project's requirement-traceability test (they belong to no user story)
pytestmark = pytest.mark.meta
DATES = ["po_date", "inv_date", "due_date", "paid_date"]


@pytest.fixture(scope="module")
def lines():
    return pd.read_csv(HERE / "data" / "la_invoices.csv", parse_dates=DATES)


@pytest.fixture(scope="module")
def invoices(lines):
    g = lines.groupby("inv_id").agg(inv=("inv_date", "min"), due=("due_date", "max"), paid=("paid_date", "max"),
                                    total=("inv_total_all", "max"), n=("amount", "size"))
    g = g[g.total > 0]
    g["late"] = (g.paid - g.due).dt.days.clip(lower=0)
    return g


@pytest.fixture(scope="module")
def res(tmp_path_factory):
    return analyse.run(out=tmp_path_factory.mktemp("out"))


def test_no_supplier_names_or_raw_ids():
    cols = set(pd.read_csv(HERE / "data" / "la_invoices.csv", nrows=1).columns)
    assert not cols & {"vendor_name", "vendor_id", "vendor_num", "inv_num", "po_num", "transaction_id"}
    ids = pd.read_csv(HERE / "data" / "la_invoices.csv", usecols=["inv_id", "po_id", "supplier_id"])
    for c, p in [("inv_id", "I"), ("po_id", "P"), ("supplier_id", "S")]:
        assert ids[c].str.fullmatch(p + r"\d{5}").all()
    for f in [*(HERE / "data").glob("*"), *(HERE / "outputs").glob("*.csv")]:
        assert not re.search(r"[CBEO]PO\d{8,}", f.read_text(encoding="utf-8")), f.name


def test_file_small_enough_for_github():
    assert (HERE / "data" / "la_invoices.csv").stat().st_size < 5_000_000


def test_dates_ordered_as_claimed(lines, invoices):
    assert (invoices.due >= invoices.inv).all()      # due date never before receipt
    assert (invoices.paid >= invoices.inv).all()     # paid never before receipt
    assert lines.paid_date.between("2025-07-01", "2026-06-30").all()   # fiscal year 2026
    assert (lines.amount > 0).all()


def test_headline_numbers_reproduce(invoices, res):
    s = res["stage_summary"].set_index("stage")
    assert len(invoices) == 6981
    assert round((invoices.paid - invoices.due).dt.days.median()) == s.loc["Due date to paid (negative = paid early)", "median_days"] == -2
    assert round(invoices.late.mean(), 1) == s.loc["Days paid after due date (on time counts as 0)", "mean_days"]
    lp = res["late_payment"].iloc[0]
    assert lp.pct_late == round(100 * (invoices.late > 0).mean(), 1)
    sz = res["size_comparison"].set_index("size_band")
    assert sz.loc["Up to $2,500", "pct_of_invoices"] == round(100 * (invoices.total <= 2500).mean(), 1)
    assert 60 < sz.loc["Up to $2,500", "pct_of_invoices"] < 70 and sz.loc["Up to $2,500", "pct_of_dollars"] < 10


def test_per_invoice_not_per_line(lines, invoices, res):
    assert len(lines) > 4 * len(invoices) * 0.9 and invoices.n.max() > 100   # many lines per invoice
    sz = res["size_comparison"]
    assert sz.invoices.sum() == len(invoices) < len(lines)
    # counting lines would put far more weight on "up to $2,500" than counting invoices does
    line_share = (lines.amount <= 2500).mean()
    assert line_share - (invoices.total <= 2500).mean() > 0.2
    ov = res["data_overview"].set_index("item").value
    assert ov["Invoices analysed"] == len(invoices) and ov["Duplicate invoice-line keys"] <= 1


def test_comparison_uses_signed_measure(res, invoices):
    row = res["comparison"].set_index("stage").loc["Paid versus due date, signed (early = negative)"]
    signed = (invoices.paid - invoices.due).dt.days
    assert row.real_mean_days == round(signed.mean(), 1) and row.real_median_days == -2   # 1.6 signed, not 4.7 floored at 0
    assert row.real_mean_days < invoices.late.mean() - 2
    assert row.model_mean_days == pytest.approx(5.27, abs=0.01)
