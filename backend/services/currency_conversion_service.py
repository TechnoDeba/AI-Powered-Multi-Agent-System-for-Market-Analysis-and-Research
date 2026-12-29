
import time
import threading
from typing import Any

import yfinance as yf


# =====================================================
# CONFIGURATION
# =====================================================

BASE_CURRENCY = "USD"

CACHE_DURATION = 60 * 60  # 1 hour

CACHE_LOCK = threading.Lock()

_RATE_CACHE: dict[str, dict[str, Any]] = {}


# =====================================================
# CURRENCY VALIDATION
# =====================================================

def normalize_currency(currency: Any) -> str | None:
    """
    Normalize a three-letter currency code.
    """

    if not isinstance(currency, str):
        return None

    currency = currency.strip().upper()

    if len(currency) != 3 or not currency.isalpha():
        return None

    return currency


# =====================================================
# EXCHANGE RATE RETRIEVAL
# =====================================================

def get_exchange_rate(
    from_currency: str,
    to_currency: str = BASE_CURRENCY,
) -> float | None:
    """
    Retrieve the exchange rate using Yahoo Finance.

    Returns:
        Amount of target currency for one unit
        of source currency.
    """

    from_currency = normalize_currency(from_currency)
    to_currency = normalize_currency(to_currency)

    if not from_currency or not to_currency:
        return None

    if from_currency == to_currency:
        return 1.0

    cache_key = f"{from_currency}_{to_currency}"

    current_time = time.time()

    # -------------------------------------------------
    # CHECK CACHE
    # -------------------------------------------------

    with CACHE_LOCK:

        cached = _RATE_CACHE.get(cache_key)

        if cached:

            age = current_time - cached["cached_at"]

            if 0 <= age < CACHE_DURATION:
                return cached["rate"]

    # -------------------------------------------------
    # FETCH RATE
    # -------------------------------------------------

    try:

        ticker_symbol = (
            f"{from_currency}{to_currency}=X"
        )

        ticker = yf.Ticker(ticker_symbol)

        history = ticker.history(
            period="5d",
            interval="1d",
        )

        if history.empty or "Close" not in history:
            return None

        rate = float(history["Close"].dropna().iloc[-1])

        if rate <= 0:
            return None

        # -------------------------------------------------
        # UPDATE CACHE
        # -------------------------------------------------

        with CACHE_LOCK:

            _RATE_CACHE[cache_key] = {
                "rate": rate,
                "cached_at": time.time(),
            }

        return rate

    except Exception as error:

        print(
            f"Currency rate retrieval failed "
            f"for {from_currency}/{to_currency}: {error}"
        )

        return None


# =====================================================
# CURRENCY CONVERSION
# =====================================================

def convert_currency(
    amount: Any,
    from_currency: str,
    to_currency: str = BASE_CURRENCY,
) -> float | None:
    """
    Convert an amount between currencies.
    """

    try:
        amount = float(amount)

    except (TypeError, ValueError, OverflowError):
        return None

    if amount <= 0:
        return None

    rate = get_exchange_rate(
        from_currency,
        to_currency,
    )

    if rate is None:
        return None

    return amount * rate


# =====================================================
# NORMALIZE MARKET CAPITALIZATION
# =====================================================

def normalize_market_cap_to_usd(
    market_cap: Any,
    currency: str,
) -> float | None:
    """
    Normalize market capitalization into USD.
    """

    return convert_currency(
        amount=market_cap,
        from_currency=currency,
        to_currency=BASE_CURRENCY,
    )
