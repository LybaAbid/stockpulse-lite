"""Product performance report with evidence-backed findings."""

import logging

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from app.data_loader import DataLoadError, load_sales_data
from app.filters import DateRange

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/report", tags=["Report"])

QUIET_DAYS = 90


class Finding(BaseModel):
    title: str
    evidence: str
    action: str


class QuietProduct(BaseModel):
    stock_code: str
    description: str
    revenue: float
    last_sale: str
    days_since_sale: int


class Report(BaseModel):
    period_start: str | None
    period_end: str | None
    findings: list[Finding]
    watchlist: list[QuietProduct]


def get_sales(dates: DateRange) -> pd.DataFrame:
    try:
        return dates.apply(load_sales_data())
    except DataLoadError as error:
        logger.error("Could not load sales data: %s", error)
        raise HTTPException(status_code=503, detail="Sales data is currently unavailable.")


def product_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per product, highest revenue first."""
    table = df.groupby("StockCode").agg(
        description=("Description", "first"),
        revenue=("Revenue", "sum"),
        units_sold=("Quantity", "sum"),
        orders=("Invoice", "nunique"),
        last_sale=("InvoiceDate", "max"),
    )
    latest = df["InvoiceDate"].max().normalize()
    table["days_since_sale"] = (latest - table["last_sale"].dt.normalize()).dt.days
    table["revenue"] = table["revenue"].round(2)
    table["last_sale"] = table["last_sale"].dt.strftime("%Y-%m-%d")
    table["status"] = "Selling"
    table.loc[table["days_since_sale"] > QUIET_DAYS, "status"] = "Gone quiet"
    return table.sort_values("revenue", ascending=False).rename_axis("stock_code").reset_index()


@router.get("", response_model=Report)
def get_report(dates: DateRange = Depends()):
    """Summarise product performance, optionally for a date range."""
    df = get_sales(dates)
    if df.empty:
        return Report(period_start=None, period_end=None, findings=[], watchlist=[])

    table = product_table(df)
    total = float(table["revenue"].sum())
    count = len(table)

    # How many of the best products are needed to reach 80% of revenue?
    needed = min(int((table["revenue"].cumsum() < total * 0.8).sum()) + 1, count)
    top = table.iloc[0]
    countries = df.groupby("Country")["Revenue"].sum()
    months = df.groupby(df["InvoiceDate"].dt.to_period("M"))["Revenue"].sum()
    quiet = table[table["status"] == "Gone quiet"]

    findings = [
        Finding(
            title="Revenue depends on a small part of the range",
            evidence=f"{needed:,} of {count:,} products ({needed / count:.1%}) bring 80% of revenue.",
            action="Check these products first when planning what to keep available.",
        ),
        Finding(
            title="Best-selling product",
            evidence=f"{top['description']} earned GBP {top['revenue']:,.2f} "
                     f"({top['revenue'] / total:.2%} of revenue).",
            action="Review how much the business relies on it.",
        ),
        Finding(
            title=f"Strongest market: {countries.idxmax()}",
            evidence=f"It provides {countries.max() / total:.2%} of revenue.",
            action="Heavy reliance on one market is a risk worth watching.",
        ),
        Finding(
            title=f"Highest-revenue month: {months.idxmax()}",
            evidence=f"GBP {months.max():,.2f} in that month, within the chosen dates.",
            action="Use earlier seasons when preparing for peak months.",
        ),
    ]
    if not quiet.empty:
        findings.append(Finding(
            title="Some products have gone quiet",
            evidence=f"{len(quiet):,} products had no sale in the last {QUIET_DAYS} days "
                     "of the period.",
            action="Check whether they are seasonal, discontinued or need promotion.",
        ))

    return Report(
        period_start=df["InvoiceDate"].min().strftime("%Y-%m-%d"),
        period_end=df["InvoiceDate"].max().strftime("%Y-%m-%d"),
        findings=findings,
        # The quiet products that used to earn the most.
        watchlist=quiet.head(10).to_dict("records"),
    )


@router.get("/products.csv")
def download_products(dates: DateRange = Depends()):
    """Download the figures for every product as a CSV file."""
    df = get_sales(dates)
    if df.empty:
        raise HTTPException(status_code=404, detail="No sales in this date range.")

    table = product_table(df)
    # Stops spreadsheet programs from reading a product name as a formula.
    table["description"] = table["description"].str.replace(r"^([=+\-@])", r"'\1", regex=True)

    return Response(
        content="\ufeff" + table.to_csv(index=False),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="product-performance.csv"'},
    )