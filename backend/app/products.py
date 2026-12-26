"""Product performance endpoints."""

import logging
from typing import Literal, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.data_loader import DataLoadError, load_sales_data
from app.filters import DateRange

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/analytics", tags=["Product Analytics"])

SORT_COLUMNS = {
    "revenue": "total_revenue",
    "quantity": "total_quantity_sold",
    "orders": "unique_orders",
    "average_price": "average_selling_price",
}


class ProductStats(BaseModel):
    """Sales figures for one product (one StockCode)."""

    stock_code: str
    description: str
    total_revenue: float
    total_quantity_sold: int
    unique_orders: int
    average_selling_price: float
    revenue_contribution_pct: float


class ProductListResponse(BaseModel):
    """A ranked list of products."""

    sort_by: str
    order: str
    total_products: int
    products: list[ProductStats]


class ProductSummaryResponse(BaseModel):
    """Headline figures across all products."""

    total_unique_products: int
    total_units_sold: int
    total_product_revenue: float
    average_revenue_per_product: float
    average_selling_price: float
    highest_revenue_product: Optional[ProductStats]
    highest_quantity_product: Optional[ProductStats]


def build_product_table(dates: DateRange) -> pd.DataFrame:
    """Return one row of sales figures per StockCode."""
    try:
        df = dates.apply(load_sales_data())
    except DataLoadError as error:
        logger.error("Could not load sales data: %s", error)
        raise HTTPException(
            status_code=503,
            detail="Sales data is currently unavailable."
        )

    table = df.groupby("StockCode", as_index=False).agg(
        description=("Description", "first"),
        total_revenue=("Revenue", "sum"),
        total_quantity_sold=("Quantity", "sum"),
        unique_orders=("Invoice", "nunique"),
    )

    table = table.rename(columns={"StockCode": "stock_code"})
    table["description"] = table["description"].fillna("Unknown product")

    revenue = table["total_revenue"].astype(float)
    quantity = table["total_quantity_sold"].astype(float)
    total = revenue.sum()

    table["average_selling_price"] = (
        revenue / quantity.where(quantity != 0)
    ).fillna(0).round(2)

    table["revenue_contribution_pct"] = (
        (revenue / total * 100).round(4) if total else 0.0
    )

    table["total_revenue"] = revenue.round(2)

    return table


def rank_products(
    table: pd.DataFrame,
    sort_by: str,
    order: str,
    limit: int
) -> list[ProductStats]:
    """Sort products and return the first limit."""
    ranked = table.sort_values(
        [SORT_COLUMNS[sort_by], "stock_code"],
        ascending=[order == "asc", True],
    )

    return [
        ProductStats(**row)
        for row in ranked.head(limit).to_dict("records")
    ]


def product_list(
    sort_by: str,
    order: str,
    limit: int,
    dates: DateRange,
) -> ProductListResponse:
    """Build the response shared by the list endpoints."""
    table = build_product_table(dates)

    return ProductListResponse(
        sort_by=sort_by,
        order=order,
        total_products=len(table),
        products=rank_products(table, sort_by, order, limit),
    )


@router.get("/top-products", response_model=ProductListResponse)
def get_top_products(
    sort_by: Literal["revenue", "quantity"] = "revenue",
    limit: int = Query(10, ge=1, le=100),
    dates: DateRange = Depends(),
):
    """Return the best-selling products."""
    return product_list(sort_by, "desc", limit, dates)


@router.get("/products/summary", response_model=ProductSummaryResponse)
def get_product_summary(dates: DateRange = Depends()):
    """Return headline product figures."""
    table = build_product_table(dates)

    count = len(table)
    units = int(table["total_quantity_sold"].sum())
    revenue = float(table["total_revenue"].sum())

    top_revenue = rank_products(table, "revenue", "desc", 1)
    top_quantity = rank_products(table, "quantity", "desc", 1)

    return ProductSummaryResponse(
        total_unique_products=count,
        total_units_sold=units,
        total_product_revenue=round(revenue, 2),
        average_revenue_per_product=round(revenue / count, 2) if count else 0.0,
        average_selling_price=round(revenue / units, 2) if units else 0.0,
        highest_revenue_product=top_revenue[0] if top_revenue else None,
        highest_quantity_product=top_quantity[0] if top_quantity else None,
    )


@router.get("/products/performance", response_model=ProductListResponse)
def get_product_performance(
    sort_by: Literal["revenue", "quantity", "orders", "average_price"] = "revenue",
    order: Literal["asc", "desc"] = "desc",
    limit: int = Query(50, ge=1, le=500),
    dates: DateRange = Depends(),
):
    """Compare products on several measures."""
    return product_list(sort_by, order, limit, dates)


@router.get("/products/low-performers", response_model=ProductListResponse)
def get_low_performers(
    metric: Literal["revenue", "quantity"] = "revenue",
    limit: int = Query(10, ge=1, le=100),
    dates: DateRange = Depends(),
):
    """Return the lowest-selling products among those with at least one sale."""
    return product_list(metric, "asc", limit, dates)