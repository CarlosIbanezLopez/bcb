from __future__ import annotations

import re
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from bs4.element import Tag

from app.schemas import ExchangeRateResponse


BCB_HOME_URL = "https://www.bcb.gob.bo/"
BOLIVIA_TIMEZONE = "America/La_Paz"
REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = "Mozilla/5.0 (compatible; BCBExchangeRateAPI/1.0)"

SPANISH_WEEKDAYS = {
    0: "lunes",
    1: "martes",
    2: "miércoles",
    3: "jueves",
    4: "viernes",
    5: "sábado",
    6: "domingo",
}

SPANISH_MONTHS = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}


class ScraperError(RuntimeError):
    pass


def scrape_exchange_rate() -> ExchangeRateResponse:
    started_at = time.perf_counter()
    timezone = ZoneInfo(BOLIVIA_TIMEZONE)
    response = fetch_homepage()
    soup = BeautifulSoup(response.text, "html.parser")

    payload = {
        "ok": True,
        "source": {
            "name": "Banco Central de Bolivia",
            "url": BCB_HOME_URL,
            "final_url": response.url,
            "http_status": response.status_code,
        },
        "scraped_at": datetime.now(timezone).isoformat(timespec="seconds"),
        "scrape_timezone": BOLIVIA_TIMEZONE,
        "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
        "exchange_rate": extract_exchange_rate(soup),
    }

    return ExchangeRateResponse.model_validate(payload)


def fetch_homepage() -> requests.Response:
    try:
        response = requests.get(
            BCB_HOME_URL,
            timeout=REQUEST_TIMEOUT_SECONDS,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise ScraperError(f"Could not fetch BCB website: {exc}") from exc

    response.encoding = response.encoding or response.apparent_encoding or "utf-8"
    return response


def extract_exchange_rate(soup: BeautifulSoup) -> dict:
    card = soup.select_one("article.is-tc-oficial")
    amount_node = select_from_card_or_page(card, soup, "span.bcb-tco-num")
    date_node = select_from_card_or_page(card, soup, "time[datetime]")

    if amount_node is None:
        raise ScraperError("Exchange rate amount was not found on the BCB page.")

    amount_text = clean_text(amount_node)
    published_date = extract_date(date_node)

    title = clean_text(card.select_one(".bcb-kpi2-name")) if card else "Tipo de cambio oficial"
    description = clean_text(card.select_one(".bcb-kpi2-sub")) if card else None

    return {
        "title": title,
        "description": description,
        "pair": "USD/BOB",
        "base_currency": "USD",
        "quote_currency": "BOB",
        "quote_unit": description,
        **decimal_fields(amount_text),
        "published_at": {
            "date": published_date.isoformat() if published_date else None,
            "label": format_spanish_date(published_date) if published_date else clean_text(date_node),
        },
        "links": extract_links(card),
    }


def select_from_card_or_page(card: Tag | None, soup: BeautifulSoup, selector: str) -> Tag | None:
    if card is not None:
        match = card.select_one(selector)
        if match is not None:
            return match

    return soup.select_one(selector)


def clean_text(node: Tag | None) -> str | None:
    if node is None:
        return None

    text = node.get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def extract_date(node: Tag | None) -> date | None:
    if node is None:
        return None

    value = node.get("datetime")
    if not value:
        return None

    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def format_spanish_date(value: date | None) -> str | None:
    if value is None:
        return None

    weekday = SPANISH_WEEKDAYS[value.weekday()]
    month = SPANISH_MONTHS[value.month]
    return f"{weekday.capitalize()} {value.day} de {month} de {value.year}"


def decimal_fields(value_text: str | None) -> dict[str, float | str | None]:
    value = parse_decimal(value_text)

    return {
        "value": float(value) if value is not None else None,
        "value_decimal": format(value, "f") if value is not None else None,
        "value_text": value_text,
    }


def parse_decimal(value: str | None) -> Decimal | None:
    if not value:
        return None

    cleaned = re.sub(r"[^\d,.\-]", "", value)
    if not cleaned:
        return None

    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")

    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def extract_links(scope: Tag | None) -> list[dict[str, str | None]]:
    if scope is None:
        return []

    links: list[dict[str, str | None]] = []
    seen_urls: set[str] = set()

    for anchor in scope.select("a[href]"):
        href = anchor.get("href", "").strip()
        if not href:
            continue

        absolute_url = urljoin(BCB_HOME_URL, href)
        if absolute_url in seen_urls:
            continue

        seen_urls.add(absolute_url)
        links.append(
            {
                "text": clean_text(anchor),
                "url": absolute_url,
            }
        )

    return links
