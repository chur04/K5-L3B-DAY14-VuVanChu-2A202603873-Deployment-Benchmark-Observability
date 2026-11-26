"""Atomic sliding window shared by every worker; credentials are hashed in keys."""
import hashlib
import math
import uuid

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

# Redis time avoids disagreements between application hosts' clocks.
SLIDING_WINDOW = r.register_script("""
local clock = redis.call('TIME')
local now = tonumber(clock[1]) + tonumber(clock[2]) / 1000000
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - 60)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[1]) then
    local first = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    return {0, tostring(tonumber(first[2]) + 60 - now)}
end
redis.call('ZADD', KEYS[1], now, ARGV[2])
redis.call('EXPIRE', KEYS[1], 61)
return {1, '0'}
""")


def check_rate_limit(key: str) -> None:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    redis_key = f"{settings.redis_key_prefix}:{settings.environment}:rate:{digest}"
    allowed, wait = SLIDING_WINDOW(
        keys=[redis_key], args=[settings.rate_limit_per_minute, uuid.uuid4().hex]
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(max(1, math.ceil(float(wait))))},
        )
