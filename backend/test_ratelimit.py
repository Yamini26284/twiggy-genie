import pytest
from fastapi import HTTPException

from ratelimit import limit


def test_blocks_after_the_limit():
    limit("t", 2)
    limit("t", 2)
    with pytest.raises(HTTPException):
        limit("t", 2)