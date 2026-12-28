"""Endpoint for revenue predictions."""

from pathlib import Path
import joblib
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from app.data_loader import load_sales_data

router = APIRouter(tags=["Prediction"])
ROOT = Path(__file__).resolve().parents[2]

# Load the saved model and total the sales for each product and month
model = joblib.load(ROOT / "revenue_model.joblib")

sales = load_sales_data()
month_of_sale = sales["InvoiceDate"].dt.to_period("M")
monthly = sales.groupby(["StockCode", month_of_sale])["Revenue"].sum()
# Label the months as text, such as "2011-11", for the lookup below.
monthly.index = monthly.index.set_levels(monthly.index.levels[1].astype(str), level=1)
del sales, month_of_sale

@router.get("/predict")
def predict(stock_code: str,
            month: str = Query("2011-12", pattern=r"^\d{4}-(0[1-9]|1[0-2])$")):
    code = stock_code.strip().upper()
    if code not in monthly.index.get_level_values("StockCode"):
        raise HTTPException(404, "Product code not found")
    if not "2010-03" <= month <= "2011-12":
        raise HTTPException(400, "Month must be from 2010-03 to 2011-12")

    # Revenue in the three months before the chosen month
    target = pd.Period(month, "M")
    last = [float(monthly[code].get(str(target - i), 0)) for i in (1, 2, 3)]

    features = pd.DataFrame([{"Last1": last[0], "Last2": last[1], "Last3": last[2],
                              "Peak": int(target.month in [9, 10, 11])}])
    value = max(0.0, float(model.predict(features)[0]))

    return {"stock_code": code, "month": month,
            "predicted_revenue": round(value, 2),
            "last_month_revenue": round(last[0], 2),
            "note": "Rough estimate, least reliable in peak months"}
