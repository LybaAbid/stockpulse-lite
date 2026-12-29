"""Searchable transaction and product tables."""

import logging
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.data_loader import DataLoadError, load_sales_data
from app.filters import DateRange
from app.products import ProductStats, build_product_table

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/tables", tags=["Tables"])

SORT_COLUMNS = {"date": "InvoiceDate", "revenue": "Revenue", "quantity": "Quantity"}


class Transaction(BaseModel):
    """One product line on an invoice."""

    invoice: str
    invoice_date: str
    stock_code: str
    description: str
    quantity: int
    price: float
    revenue: float
    customer_id: str | None
    country: str


class TransactionPage(BaseModel):
    total_rows: int
    page: int
    total_pages: int
    transactions: list[Transaction]


class ProductPage(BaseModel):
    total_rows: int
    page: int
    total_pages: int
    products: list[ProductStats]


def contains(column: pd.Series, text: str) -> pd.Series:
    """True where the column contains the text, ignoring upper and lower case."""
    return column.str.contains(text, case=False, regex=False, na=False)


@router.get("/transactions", response_model=TransactionPage)
def get_transactions(
    search: str = Query("", max_length=100),
    sort_by: Literal["date", "revenue", "quantity"] = "date",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    dates: DateRange = Depends(),
):
    """Search invoice lines by invoice, product, country or customer ID."""
    try:
        df = dates.apply(load_sales_data())
    except DataLoadError as error:
        logger.error("Could not load sales data: %s", error)
        raise HTTPException(status_code=503, detail="Sales data is currently unavailable.")

    text = search.strip()
    if text:
        matches = (
            contains(df["Invoice"], text)
            | contains(df["StockCode"], text)
            | contains(df["Description"], text)
            | contains(df["Country"], text)
        )
        if text.isdecimal():
            matches |= df["Customer ID"] == float(text)
        df = df[matches]

    total = len(df)
    start = (page - 1) * page_size
    rows = df.sort_values(SORT_COLUMNS[sort_by], ascending=order == "asc", kind="stable")

    return TransactionPage(
        total_rows=total,
        page=page,
        total_pages=-(-total // page_size),  # division rounded up
        transactions=[
            Transaction(
                invoice=row["Invoice"],
                invoice_date=row["InvoiceDate"].strftime("%Y-%m-%d %H:%M"),
                stock_code=row["StockCode"],
                description=row["Description"],
                quantity=int(row["Quantity"]),
                price=float(row["Price"]),
                revenue=round(float(row["Revenue"]), 2),
                customer_id=None if pd.isna(row["Customer ID"]) else str(int(row["Customer ID"])),
                country=row["Country"],
            )
            for row in rows.iloc[start : start + page_size].to_dict("records")
        ],
    )


@router.get("/products", response_model=ProductPage)
def search_products(
    search: str = Query("", max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    dates: DateRange = Depends(),
):
    """Search all products by stock code or description, highest revenue first."""
    table = build_product_table(dates)

    text = search.strip()
    if text:
        table = table[contains(table["stock_code"], text) | contains(table["description"], text)]

    total = len(table)
    start = (page - 1) * page_size
    rows = table.sort_values(["total_revenue", "stock_code"], ascending=[False, True])

    return ProductPage(
        total_rows=total,
        page=page,
        total_pages=-(-total // page_size),
        products=rows.iloc[start : start + page_size].to_dict("records"),
    )