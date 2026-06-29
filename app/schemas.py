from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(ApiModel):
    name: str
    url: str
    final_url: str
    http_status: int


class PublishedAt(ApiModel):
    date: str | None
    label: str | None


class ExchangeRateLink(ApiModel):
    text: str | None
    url: str


class ExchangeRate(ApiModel):
    title: str | None
    description: str | None
    pair: str
    base_currency: str
    quote_currency: str
    quote_unit: str | None
    value: float | None
    value_decimal: str | None
    value_text: str | None
    published_at: PublishedAt
    links: list[ExchangeRateLink]


class ExchangeRateResponse(ApiModel):
    ok: bool
    source: Source
    scraped_at: str
    scrape_timezone: str
    duration_ms: float
    exchange_rate: ExchangeRate
