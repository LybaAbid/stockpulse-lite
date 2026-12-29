"""Entry point of the StockPulse Lite backend."""

import asyncio
import logging

from fastapi import FastAPI
from pydantic import BaseModel

from app.countries import router as countries_router
from app.customers import router as customers_router
from app.dashboard import router as dashboard_router
from app.estimate import router as estimate_router
from app.predict import router as predict_router
from app.products import router as products_router
from app.revenue import router as revenue_router
from app.transactions import router as transactions_router
from app.report import router as report_router

app = FastAPI(
    title="StockPulse Lite API",
    description="Business intelligence and sales analytics API for small retailers.",
    version="0.1.0",
)
app.include_router(dashboard_router)
app.include_router(revenue_router)
app.include_router(products_router)
app.include_router(countries_router)
app.include_router(customers_router)
app.include_router(transactions_router)
app.include_router(estimate_router)
app.include_router(predict_router)
app.include_router(report_router)

# The assistant downloads a model when it loads. If that fails, keep the dashboard running.
try:
    from app.assistant import router as assistant_router

    app.include_router(assistant_router)
except Exception:
    logging.getLogger(__name__).exception("The assistant could not be loaded.")


# The server has little memory, and each data request needs some while it runs.
# So data requests wait their turn instead of all running together.
data_lock = asyncio.Semaphore(1)


@app.middleware("http")
async def one_data_request_at_a_time(request, call_next):
    if request.url.path == "/health":
        return await call_next(request)
    async with data_lock:
        return await call_next(request)


class HealthResponse(BaseModel):
    """Shape of the data returned by the health check."""

    status: str
    message: str


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    """Confirm that the backend is running."""
    return HealthResponse(status="ok", message="StockPulse Lite backend is running")