"""Tests for the per-analysis rematch limiter."""

from mirror_api.rematch_limiter import RematchLimiter


def test_allows_two_attempts_per_analysis():
    now = [0.0]
    limiter = RematchLimiter(max_attempts=2, ttl_seconds=30, clock=lambda: now[0])

    assert limiter.try_acquire("an_1") is True
    assert limiter.try_acquire("an_1") is True
    assert limiter.try_acquire("an_1") is False


def test_independent_analysis_ids():
    limiter = RematchLimiter(max_attempts=1)

    assert limiter.try_acquire("an_1") is True
    assert limiter.try_acquire("an_2") is True
    assert limiter.try_acquire("an_1") is False


def test_attempts_reset_after_ttl():
    now = [0.0]
    limiter = RematchLimiter(max_attempts=1, ttl_seconds=30, clock=lambda: now[0])

    assert limiter.try_acquire("an_1") is True
    assert limiter.try_acquire("an_1") is False

    now[0] = 31.0

    assert limiter.try_acquire("an_1") is True
