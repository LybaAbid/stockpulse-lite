"""Entry point of the StockPulse Lite backend."""

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(
    title="StockPulse Lite API",
    description="Business intelligence and sales analytics API for small retailers.",
    version="0.1.0",
)


class HealthResponse(BaseModel):
    """Shape of the data returned by the health check."""

    status: str
    message: str


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    """Confirm that the backend is running."""
    return HealthResponse(status="ok", message="StockPulse Lite backend is running")