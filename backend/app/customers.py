"""Customer repeat-purchase and RFM analysis."""

import logging

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.data_loader import DataLoadError, load_sales_data
from app.filters import DateRange

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/analytics", tags=["Customer Analytics"])


class CustomerGroup(BaseModel):
    """Figures for a group of customers."""

    name: str
    customers: int
    orders: int
    revenue: float
    average_order_value: float


class TopCustomer(BaseModel):
    customer_id: str
    orders: int
    revenue: float
    days_since_last_order: int
    segment: str


class CustomerResponse(BaseModel):
    identified_customers: int
    repeat_customers: int
    repeat_rate_pct: float
    average_orders_per_customer: float
    revenue_without_customer_id_pct: float
    purchase_types: list[CustomerGroup]
    segments: list[CustomerGroup]
    top_customers: list[TopCustomer]


def summarise(customers: pd.DataFrame, column: str) -> list[CustomerGroup]:
    """Total the customers, orders and revenue for each value of `column`."""
    groups = customers.groupby(column).agg(
        customers=("orders", "size"), orders=("orders", "sum"), revenue=("revenue", "sum")
    )
    return [
        CustomerGroup(
            name=name,
            customers=int(row.customers),
            orders=int(row.orders),
            revenue=round(float(row.revenue), 2),
            average_order_value=round(float(row.revenue / row.orders), 2),
        )
        for name, row in groups.sort_values("revenue", ascending=False).iterrows()
    ]


def add_segments(customers: pd.DataFrame) -> pd.DataFrame:
    """Score Recency, Frequency and Monetary value from 1 to 3 and name a segment."""

    def score(values: pd.Series, higher_is_better: bool = True) -> pd.Series:
        # Position among all customers (0 to 1), split into thirds. Ties score alike.
        return np.ceil(values.rank(pct=True, ascending=higher_is_better) * 3)

    r = score(customers["recency"], higher_is_better=False)
    f = score(customers["orders"])
    m = score(customers["revenue"])

    # Our own simple rules. The first one that matches wins.
    customers["segment"] = np.select(
        [
            (r == 3) & (f == 3) & (m == 3),
            (r >= 2) & (f == 3),
            (r == 3) & (f == 1),
            (r == 1) & ((f >= 2) | (m >= 2)),
            r == 1,
        ],
        ["Champions", "Loyal", "New or occasional", "At risk", "Inactive"],
        default="Regular",
    )
    return customers


@router.get("/customers", response_model=CustomerResponse)
def get_customer_analysis(dates: DateRange = Depends()):
    """Analyse customers who have an ID, optionally for a date range."""
    try:
        df = dates.apply(load_sales_data())
    except DataLoadError as error:
        logger.error("Could not load sales data: %s", error)
        raise HTTPException(status_code=503, detail="Sales data is currently unavailable.")

    known = df[df["Customer ID"].notna()]
    total_revenue = float(df["Revenue"].sum())
    unknown_revenue = total_revenue - float(known["Revenue"].sum())
    unknown_pct = round(unknown_revenue / total_revenue * 100, 2) if total_revenue else 0.0

    if known.empty:
        return CustomerResponse(
            identified_customers=0, repeat_customers=0, repeat_rate_pct=0,
            average_orders_per_customer=0, revenue_without_customer_id_pct=unknown_pct,
            purchase_types=[], segments=[], top_customers=[],
        )

    customers = known.groupby("Customer ID").agg(
        orders=("Invoice", "nunique"),
        revenue=("Revenue", "sum"),
        last_order=("InvoiceDate", "max"),
    )
    # Days are counted back from the latest sale in the chosen period.
    latest_day = known["InvoiceDate"].max().normalize()
    customers["recency"] = (latest_day - customers["last_order"].dt.normalize()).dt.days
    customers["type"] = np.where(customers["orders"] > 1, "Repeat", "One-time")
    customers = add_segments(customers)

    count = len(customers)
    repeat = int((customers["orders"] > 1).sum())
    top = customers.sort_values("revenue", ascending=False).head(10)

    return CustomerResponse(
        identified_customers=count,
        repeat_customers=repeat,
        repeat_rate_pct=round(repeat / count * 100, 2),
        average_orders_per_customer=round(float(customers["orders"].mean()), 2),
        revenue_without_customer_id_pct=unknown_pct,
        purchase_types=summarise(customers, "type"),
        segments=summarise(customers, "segment"),
        top_customers=[
            TopCustomer(
                customer_id=str(int(customer_id)),
                orders=int(row.orders),
                revenue=round(float(row.revenue), 2),
                days_since_last_order=int(row.recency),
                segment=row.segment,
            )
            for customer_id, row in top.iterrows()
        ],
    )