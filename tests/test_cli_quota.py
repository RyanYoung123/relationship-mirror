"""Per-day CLI call quota."""

from datetime import date

import pytest

from mirror_api.cli_quota import DailyQuota


def test_default_daily_limit_is_5000():
    quota = DailyQuota()

    assert quota.limit == 5000
    assert all(quota.try_acquire() for _ in range(5000))
    assert quota.try_acquire() is False


def test_custom_limit_is_enforced():
    quota = DailyQuota(limit=2)

    assert quota.try_acquire() is True
    assert quota.try_acquire() is True
    assert quota.try_acquire() is False
    assert quota.used == 2


def test_counter_resets_on_next_utc_day():
    current = [date(2026, 11, 22)]
    quota = DailyQuota(limit=1, today=lambda: current[0])

    assert quota.try_acquire() is True
    assert quota.try_acquire() is False

    current[0] = date(2026, 11, 23)

    assert quota.try_acquire() is True
    assert quota.used == 1


def test_limit_must_be_positive():
    with pytest.raises(ValueError):
        DailyQuota(limit=0)
