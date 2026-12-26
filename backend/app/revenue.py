"""Revenue analytics endpoints."""

import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.data_loader import DataLoadError, load_sales_data
from app.filters import DateRange

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/analytics", tags=["Revenue Analytics"])

# For each period: the Pandas period code and the label format.
PERIODS = {
    "daily": ("D", "%Y-%m-%d"),
    "weekly": ("W-SUN", "%Y-%m-%d"),  # Monday to Sunday, labelled by the Monday
    "monthly": ("M", "%Y-%m"),
}


class RevenuePoint(BaseModel):
    """Sales figures for one day, week or month."""

    period_label: str
    total_revenue: float
    total_orders: int
    total_customers: int


class RevenueTrendResponse(BaseModel):
    """Revenue trend, oldest period first."""

    period: str
    data: list[RevenuePoint]


@router.get("/revenue-trend", response_model=RevenueTrendResponse)
def get_revenue_trend(
    period: Literal["daily", "weekly", "monthly"] = "monthly",
    dates: DateRange = Depends(),
):
    """Return revenue, orders and customers for each period that had sales."""
    try:
        df = dates.apply(load_sales_data())
    except DataLoadError as error:
        logger.error("Could not load sales data: %s", error)
        raise HTTPException(status_code=503, detail="Sales data is currently unavailable.")

    if df.empty:
        return RevenueTrendResponse(period=period, data=[])

    frequency, label_format = PERIODS[period]

    # Group by a separate Series, so no column is added to the DataFrame.
    # Rows with a missing date are left out of the groups automatically.
    periods = df["InvoiceDate"].dt.to_period(frequency)
    summary = (
        df.groupby(periods)
        .agg(
            total_revenue=("Revenue", "sum"),
            total_orders=("Invoice", "nunique"),
            total_customers=("Customer ID", "nunique"),
        )
        .sort_index()
    )

    data = [
        RevenuePoint(
            period_label=row.Index.start_time.strftime(label_format),
            total_revenue=round(float(row.total_revenue), 2),
            total_orders=int(row.total_orders),
            total_customers=int(row.total_customers),
        )
        for row in summary.itertuples()
    ]

    return RevenueTrendResponse(period=period, data=data)