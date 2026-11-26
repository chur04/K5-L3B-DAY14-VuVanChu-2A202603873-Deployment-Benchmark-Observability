"""Shared daily service budget: atomically reserve a bounded call, then settle usage.

Money is stored as integer nanodollars. A UTC date in the key defines the billing
period; expiry only cleans up old keys. If a process crashes after reservation,
that reservation stays counted conservatively until expiry.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = Decimal("0.00015")
PRICE_OUTPUT_PER_1K = Decimal("0.0006")
UNITS_PER_USD = 1_000_000_000

RESERVE = r.register_script("""
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local estimate = tonumber(ARGV[1])
if current + estimate > tonumber(ARGV[2]) then return 0 end
redis.call('INCRBY', KEYS[1], estimate)
redis.call('EXPIRE', KEYS[1], 172800)
return 1
""")
SETTLE = r.register_script("""
local total = redis.call('INCRBY', KEYS[1], ARGV[1])
redis.call('EXPIRE', KEYS[1], 172800)
return total
""")


@dataclass(frozen=True)
class Reservation:
    key: str
    units: int


def cost_units(input_tokens: int, output_tokens: int) -> int:
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts must be non-negative")
    dollars = (input_tokens * PRICE_INPUT_PER_1K + output_tokens * PRICE_OUTPUT_PER_1K) / 1000
    return int((dollars * UNITS_PER_USD).to_integral_value(rounding=ROUND_CEILING))


def check_budget(input_tokens: int = 1, max_output_tokens: int = 1) -> Reservation:
    day = datetime.now(timezone.utc).date().isoformat()
    key = f"{settings.redis_key_prefix}:{settings.environment}:budget:{day}"
    estimate = cost_units(input_tokens, max_output_tokens)
    limit = int(Decimal(str(settings.daily_budget_usd)) * UNITS_PER_USD)
    if not RESERVE(keys=[key], args=[estimate, limit]):
        raise HTTPException(status_code=402, detail="Daily budget exhausted")
    return Reservation(key, estimate)


def record_cost(input_tokens: int, output_tokens: int, reservation: Reservation) -> float:
    actual = cost_units(input_tokens, output_tokens)
    if actual > reservation.units:
        # The mock's maximum response size is bounded before admission.
        # A provider integration must enforce its configured output-token limit.
        raise ValueError("Actual cost exceeded reserved upper bound")
    SETTLE(keys=[reservation.key], args=[actual - reservation.units])
    return actual / UNITS_PER_USD


def release_budget(reservation: Reservation) -> None:
    SETTLE(keys=[reservation.key], args=[-reservation.units])
