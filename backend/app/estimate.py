"""Next-month product revenue estimates using our teammate's model."""

import logging
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

from app.data_loader import DataLoadError, load_sales_data

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/estimate", tags=["Revenue Estimation"])

MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "revenue_model.joblib"

# These settings must match the training code.
FEATURES = ["Last1", "Last2", "Last3", "Peak"]
PEAK_MONTHS = [9, 10, 11]
FIRST_INCOMPLETE_MONTH = pd.Period("2011-12", "M")
TEST_MONTHS = [pd.Period(month, "M") for month in ("2011-09", "2011-10", "2011-11")]
MIN_SELLING_MONTHS = 12


class Product(BaseModel):
    stock_code: str
    description: str


class Scores(BaseModel):
    mae: float
    rmse: float
    r2: float


class MonthValue(BaseModel):
    month: str
    actual: float | None
    model: float | None
    baseline: float | None


class Estimate(BaseModel):
    stock_code: str
    description: str
    estimate_month: str
    model_estimate: float
    baseline_estimate: float
    model_scores: Scores
    baseline_scores: Scores
    history: list[MonthValue]


def predict(model, rows: pd.DataFrame):
    """Run the model. Negative revenue is not possible, so the minimum is 0."""
    return model.predict(rows[FEATURES]).clip(0)


def make_inputs(monthly: pd.DataFrame, month: pd.Period) -> pd.DataFrame:
    """Build the model's inputs for every product for one month."""
    rows = pd.DataFrame({f"Last{i}": monthly.loc[month - i] for i in (1, 2, 3)})
    rows["Peak"] = int(month.month in PEAK_MONTHS)
    return rows


def score(actual: pd.Series, predicted: pd.Series) -> Scores:
    return Scores(
        mae=round(float(mean_absolute_error(actual, predicted)), 2),
        rmse=round(float(root_mean_squared_error(actual, predicted)), 2),
        r2=round(float(r2_score(actual, predicted)), 3),
    )


@lru_cache(maxsize=1)
def prepare():
    """Load the model and monthly revenue, and test the model. Done once."""
    model = joblib.load(MODEL_PATH)  # only ever load model files you trust
    df = load_sales_data()

    month = df["InvoiceDate"].dt.to_period("M")
    monthly = df.groupby([month, "StockCode"])["Revenue"].sum().unstack(fill_value=0)
    monthly = monthly[monthly.index < FIRST_INCOMPLETE_MONTH]
    enough = (monthly[monthly.index < TEST_MONTHS[0]] > 0).sum() >= MIN_SELLING_MONTHS
    monthly = monthly.loc[:, enough]
    names = df.groupby("StockCode")["Description"].first()

    actual, model_guess, baseline_guess = [], [], []
    for test_month in TEST_MONTHS:
        rows = make_inputs(monthly, test_month)
        actual.append(monthly.loc[test_month])
        model_guess.append(pd.Series(predict(model, rows), index=rows.index))
        baseline_guess.append(rows["Last1"])

    actual = pd.concat(actual)
    scores = (score(actual, pd.concat(model_guess)), score(actual, pd.concat(baseline_guess)))
    return model, monthly, names, scores


def get_prepared():
    try:
        return prepare()
    except (DataLoadError, OSError) as error:
        logger.error("Could not prepare estimates: %s", error)
        raise HTTPException(status_code=503, detail="Revenue estimation is currently unavailable.")


@router.get("/products", response_model=list[Product])
def list_products(search: str = Query("", max_length=100)):
    """Find products that can be estimated."""
    _, monthly, names, _ = get_prepared()
    names = names.loc[monthly.columns]
    text = search.strip()
    if text:
        match = names.str.contains(text, case=False, regex=False, na=False)
        match |= names.index.str.contains(text, case=False, regex=False)
        names = names[match]
    # Best sellers of the last three complete months come first.
    order = monthly[names.index].tail(3).sum().sort_values(ascending=False).head(20)
    return [Product(stock_code=code, description=names[code]) for code in order.index]


@router.get("", response_model=Estimate)
def get_estimate(stock_code: str):
    """Estimate one product's revenue for the month after the last complete month."""
    model, monthly, names, (model_scores, baseline_scores) = get_prepared()
    if stock_code not in monthly.columns:
        raise HTTPException(status_code=404, detail="This product cannot be estimated.")

    next_month = monthly.index[-1] + 1
    history = []
    for month in [*monthly.index, next_month]:
        actual = float(monthly.at[month, stock_code]) if month in monthly.index else None
        guess = baseline = None
        # Only months the model did not learn from get an estimate.
        if month >= TEST_MONTHS[0]:
            rows = make_inputs(monthly, month).loc[[stock_code]]
            guess = round(float(predict(model, rows)[0]), 2)
            baseline = round(float(rows["Last1"].iloc[0]), 2)
        history.append(MonthValue(
            month=str(month),
            actual=None if actual is None else round(actual, 2),
            model=guess,
            baseline=baseline,
        ))

    return Estimate(
        stock_code=stock_code,
        description=names[stock_code],
        estimate_month=str(next_month),
        model_estimate=history[-1].model,
        baseline_estimate=history[-1].baseline,
        model_scores=model_scores,
        baseline_scores=baseline_scores,
        history=history,
    )