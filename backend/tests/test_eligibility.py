from datetime import datetime, timedelta, timezone

from app.services.eligibility import (
    check_nth_visit,
    check_once_per_30_days
)


def test_nth_visit_eligibility():

    now = datetime.now(timezone.utc)

    visits = [
        now - timedelta(days=5),
        now - timedelta(days=3)
    ]

    assert check_nth_visit(visits, 3) is True


def test_nth_visit_not_eligible():

    now = datetime.now(timezone.utc)

    visits = [
        now - timedelta(days=5)
    ]

    assert check_nth_visit(visits, 3) is False


def test_once_per_30_days_allowed():

    old_redemptions = [
        datetime.now(timezone.utc) - timedelta(days=40)
    ]

    assert check_once_per_30_days(old_redemptions) is True


def test_once_per_30_days_blocked():

    recent_redemptions = [
        datetime.now(timezone.utc) - timedelta(days=10)
    ]

    assert check_once_per_30_days(recent_redemptions) is False