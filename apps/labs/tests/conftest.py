"""Shared FastAPI application test isolation."""

import pytest
from starlette.datastructures import State

from apps.labs.main import app
from apps.labs.rate_limiting import InMemoryRateLimiter


@pytest.fixture(autouse=True)  # ruff: ignore[pytest-fixture-autouse] - Isolate shared app state for every request test.
def reset_app_state(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent process-local request counts from leaking between tests."""
    monkeypatch.setattr(app, "state", State({key: app.state[key] for key in app.state}))
    app.state.rate_limiter = InMemoryRateLimiter()
