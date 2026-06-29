from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import ExchangeRateResponse
from app.scraper import BCB_HOME_URL, ScraperError, scrape_exchange_rate


app = FastAPI(
    title="BCB Exchange Rate API",
    description="Fresh web scraping API for the official exchange rate published by the Banco Central de Bolivia.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict:
    return {
        "service": "BCB Exchange Rate API",
        "source": BCB_HOME_URL,
        "endpoints": {
            "exchange_rate": "/api/exchange-rate",
            "health": "/health",
            "docs": "/docs",
        },
    }


@app.get("/health")
def health() -> dict[str, bool | str]:
    return {
        "ok": True,
        "service": "bcb-exchange-rate-api",
    }


@app.get("/api/exchange-rate", response_model=ExchangeRateResponse)
def get_exchange_rate() -> ExchangeRateResponse:
    try:
        return scrape_exchange_rate()
    except ScraperError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
