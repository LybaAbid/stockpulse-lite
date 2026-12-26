"""Country performance endpoints."""

import logging
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.data_loader import DataLoadError, load_sales_data
from app.filters import DateRange

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/analytics", tags=["Country Analytics"])

# Label used by the dataset for an unknown country. Missing values get it too.
UNKNOWN = "Unspecified"

# Names used in the API, mapped to columns of the country table.
SORT_COLUMNS = {
    "revenue": "total_revenue",
    "orders": "unique_orders",
    "quantity": "total_quantity_sold",
    "customers": "unique_customers",
    "average_order_value": "average_order_value",
}


class CountryStats(BaseModel):
    """Sales figures for one country."""

    country: str
    total_revenue: float
    unique_orders: int
    unique_customers: int
    total_quantity_sold: int
    average_order_value: float
    revenue_contribution_pct: float


class CountryListResponse(BaseModel):
    """A ranked list of countries."""

    sort_by: str
    order: str
    total_entries: int
    countries: list[CountryStats]


class CountrySummaryResponse(BaseModel):
    """Headline figures across all countries."""

    total_countries: int
    total_revenue: float
    total_orders: int
    total_customers: int
    highest_revenue_country: CountryStats | None
    highest_orders_country: CountryStats | None


def get_sales() -> pd.DataFrame:
    """Load the sales data, turning a loading failure into a 503 response."""
    try:
        return load_sales_data()
    except DataLoadError as error:
        logger.error("Could not load sales data: %s", error)
        raise HTTPException(status_code=503, detail="Sales data is currently unavailable.")


def build_country_table(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row of sales figures per country."""
    # A separate Series, so the DataFrame itself is not changed.
    countries = df["Country"].fillna(UNKNOWN).str.strip().replace("", UNKNOWN)

    table = df.groupby(countries).agg(
        total_revenue=("Revenue", "sum"),
        unique_orders=("Invoice", "nunique"),
        unique_customers=("Customer ID", "nunique"),
        total_quantity_sold=("Quantity", "sum"),
    )
    table = table.rename_axis("country").reset_index()

    revenue = table["total_revenue"].astype(float)
    orders = table["unique_orders"].astype(float)
    total = revenue.sum()

    table["average_order_value"] = (revenue / orders.where(orders != 0)).fillna(0).round(2)
    table["revenue_contribution_pct"] = (revenue / total * 100).round(4) if total else 0.0
    table["total_revenue"] = revenue.round(2)
    return table


def rank_countries(table: pd.DataFrame, sort_by: str, order: str, limit: int) -> list[CountryStats]:
    """Sort countries and return the first `limit`. Ties are ordered by name."""
    ranked = table.sort_values(
        [SORT_COLUMNS[sort_by], "country"],
        ascending=[order == "asc", True],
    )
    return [CountryStats(**row) for row in ranked.head(limit).to_dict("records")]


def country_list(table: pd.DataFrame, sort_by: str, order: str, limit: int) -> CountryListResponse:
    """Build the response shared by the three list endpoints."""
    return CountryListResponse(
        sort_by=sort_by,
        order=order,
        total_entries=len(table),
        countries=rank_countries(table, sort_by, order, limit),
    )


@router.get("/countries/summary", response_model=CountrySummaryResponse)
def get_country_summary(dates: DateRange = Depends()):
    """Return headline country figures."""
    df = dates.apply(get_sales())
    table = build_country_table(df)
    known = table[table["country"] != UNKNOWN]
    top_revenue = rank_countries(known, "revenue", "desc", 1)
    top_orders = rank_countries(known, "orders", "desc", 1)

    return CountrySummaryResponse(
        total_countries=len(known),
        total_revenue=round(float(df["Revenue"].sum()), 2),
        total_orders=int(df["Invoice"].nunique()),
        # Counted from all rows: some customers appear under two countries.
        total_customers=int(df["Customer ID"].nunique()),
        highest_revenue_country=top_revenue[0] if top_revenue else None,
        highest_orders_country=top_orders[0] if top_orders else None,
    )


@router.get("/top-countries", response_model=CountryListResponse)
def get_top_countries(
    sort_by: Literal["revenue", "orders", "quantity"] = "revenue",
    limit: int = Query(10, ge=1, le=100),
    dates: DateRange = Depends(),
):
    """Return the leading countries."""
    table = build_country_table(dates.apply(get_sales()))
    return country_list(table, sort_by, "desc", limit)


@router.get("/countries/performance", response_model=CountryListResponse)
def get_country_performance(
    sort_by: Literal["revenue", "orders", "quantity", "customers", "average_order_value"] = "revenue",
    order: Literal["asc", "desc"] = "desc",
    limit: int = Query(100, ge=1, le=100),
    dates: DateRange = Depends(),
):
    """Compare countries on all measures."""
    table = build_country_table(dates.apply(get_sales()))
    return country_list(table, sort_by, order, limit)


@router.get("/countries/low-performers", response_model=CountryListResponse)
def get_low_performing_countries(
    sort_by: Literal["revenue", "orders", "quantity"] = "revenue",
    limit: int = Query(10, ge=1, le=100),
    dates: DateRange = Depends(),
):
    """Return the lowest-selling countries, leaving out the unknown label."""
    table = build_country_table(dates.apply(get_sales()))
    return country_list(table[table["country"] != UNKNOWN], sort_by, "asc", limit)