"""Date filtering shared by the analytics endpoints."""

from datetime import date

import pandas as pd
from fastapi import HTTPException


class DateRange:
    """Optional start and end dates taken from the URL. Both days are included."""

    def __init__(self, start_date: date | None = None, end_date: date | None = None):
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=422, detail="start_date cannot be after end_date.")
        self.start_date = start_date
        self.end_date = end_date

    def apply(self, df: pd.DataFrame) -> pd.DataFrame:
        """Return only the rows inside the date range. `df` is not changed."""
        if self.start_date is None and self.end_date is None:
            return df

        dates = df["InvoiceDate"]
        if dates.is_monotonic_increasing:
            # The rows are in date order, so take one slice without copying the data.
            first, last = 0, len(df)
            if self.start_date:
                first = dates.searchsorted(pd.Timestamp(self.start_date))
            if self.end_date:
                last = dates.searchsorted(pd.Timestamp(self.end_date) + pd.Timedelta(days=1))
            return df.iloc[first:last]

        # normalize() removes the time, so late sales on the end date still count.
        days = df["InvoiceDate"].dt.normalize()
        keep = pd.Series(True, index=df.index)

        if self.start_date:
            keep &= days >= pd.Timestamp(self.start_date)
        if self.end_date:
            keep &= days <= pd.Timestamp(self.end_date)

        return df[keep]