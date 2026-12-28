"""Load the cleaned sales data once and share it with the rest of the backend."""

from functools import lru_cache
from pathlib import Path

import pandas as pd

# This file is in backend/app/, so parents[2] is the project root.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
# Use the plain CSV if it is there, otherwise the compressed copy kept in Git.
DATA_PATH = DATA_DIR / "clean_sales.csv"
if not DATA_PATH.is_file():
    DATA_PATH = DATA_DIR / "clean_sales.csv.gz"

# Text that repeats on many rows.
TEXT_COLUMNS = ["Invoice", "StockCode", "Description", "Country"]

EXPECTED_COLUMNS = [
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
    "Revenue",
]


class DataLoadError(Exception):
    """Raised when the sales data cannot be loaded."""


@lru_cache(maxsize=1)
def _read_sales_csv() -> pd.DataFrame:
    """Read and check the CSV. A successful result is remembered."""
    if not DATA_PATH.is_file():
        raise DataLoadError(f"Sales data file not found: {DATA_PATH}")

    try:
        df = pd.read_csv(
            DATA_PATH,
            # Read each different text once instead of once per row.
            dtype={name: "category" for name in TEXT_COLUMNS},
            parse_dates=["InvoiceDate"],
        )
    except (OSError, ValueError) as error:
        raise DataLoadError(f"Could not read {DATA_PATH}: {error}") from error

    missing = [column for column in EXPECTED_COLUMNS if column not in df.columns]
    if missing:
        raise DataLoadError(f"Sales data is missing columns: {missing}")

    if df.empty:
        raise DataLoadError("Sales data file has no rows.")

    # Pandas leaves the column as text if any date cannot be understood.
    if not pd.api.types.is_datetime64_any_dtype(df["InvoiceDate"]):
        raise DataLoadError("InvoiceDate contains values that are not valid dates.")

    # Back to ordinary text. Rows with the same value now share one string in memory.
    for name in TEXT_COLUMNS:
        df[name] = df[name].cat.rename_categories(str).astype("str")

    return df


def load_sales_data() -> pd.DataFrame:
    """Return the sales data as a DataFrame."""
    # A shallow copy is cheap. With pandas 3, changing it leaves the cache intact.
    return _read_sales_csv().copy(deep=False)