"""Shared test fixtures."""

import pytest

from app.main import RateLimitMiddleware, app


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """Keep the in-memory rate limiter isolated between tests."""

    yield
    stack = getattr(app, "middleware_stack", None)
    while stack is not None:
        if isinstance(stack, RateLimitMiddleware):
            stack.requests.clear()
        stack = getattr(stack, "app", None)