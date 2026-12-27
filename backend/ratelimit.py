import time
from collections import defaultdict, deque

from fastapi import HTTPException

hits = defaultdict(deque)  # in memory, so it resets on restart


def limit(key, max_calls, seconds=60):
    now = time.monotonic()
    calls = hits[key]
    while calls and calls[0] <= now - seconds:
        calls.popleft()
    if len(calls) >= max_calls:
        raise HTTPException(status_code=429, detail="Too many requests, please wait a minute")
    calls.append(now)