"""Executive dashboard endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.data_loader import DataLoadError, load_sales_data
from app.filters import DateRange

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


class KPIResponse(BaseModel):
    """Headline figures for the dashboard."""

    total_revenue: float
    total_orders: int
    total_customers: int
    average_order_value: float
    total_units_sold: int


@router.get("/kpis", response_model=KPIResponse)
def get_kpis(dates: DateRange = Depends()):
    """Return headline KPIs, optionally for a date range."""
    try:
        df = dates.apply(load_sales_data())
    except DataLoadError as error:
        # Keep the details (such as file paths) in the server log only.
        logger.error("Could not load sales data: %s", error)
        raise HTTPException(status_code=503, detail="Sales data is currently unavailable.")

    total_revenue = float(df["Revenue"].sum())
    total_orders = int(df["Invoice"].nunique())
    total_customers = int(df["Customer ID"].nunique())  # ignores missing IDs
    average_order_value = total_revenue / total_orders if total_orders else 0.0
    total_units_sold = int(df["Quantity"].sum())

    return KPIResponse(
        total_revenue=round(total_revenue, 2),
        total_orders=total_orders,
        total_customers=total_customers,
        average_order_value=round(average_order_value, 2),
        total_units_sold=total_units_sold,
    )