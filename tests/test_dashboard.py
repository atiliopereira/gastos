from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from finance.dashboard import build_dashboard, nice_ceiling
from finance.models import Category, Currency, Kind, Transaction
from finance.months import Month
from finance.templatetags.money import gs_compact, pct

pytestmark = pytest.mark.django_db

NOV = Month(2026, 11)


@pytest.fixture
def transport(db):
    return Category.objects.create(name="Transporte", kind=Kind.EXPENSE)


def tx(category, person, amount, day=date(2026, 11, 10), **kwargs):
    return Transaction.objects.create(
        kind=category.kind,
        category=category,
        person=person,
        created_by=person,
        amount=Decimal(amount),
        date=day,
        **kwargs,
    )


@pytest.fixture
def household(user, other_user, income_category, expense_category, transport):
    # Ana (user): earns 10M, spends 2M + 1M = 3M (30%)
    # Juan (other_user): earns 4M, spends 3M + USD 100 × 7000 = 3.7M (92.5%)
    tx(income_category, user, "10000000")
    tx(expense_category, user, "2000000")
    tx(transport, user, "1000000")
    tx(income_category, other_user, "4000000")
    tx(expense_category, other_user, "3000000")
    tx(transport, other_user, "100", currency=Currency.USD, exchange_rate=Decimal("7000"))
    # Previous month and outside the 12-month window
    tx(expense_category, user, "500000", day=date(2026, 10, 3))
    tx(expense_category, user, "999", day=date(2025, 11, 30))
    return user, other_user


class TestBuildDashboard:
    def test_totals_and_deltas(self, household):
        data = build_dashboard(NOV)
        assert data["totals"].income == 14_000_000
        assert data["totals"].expense == 6_700_000
        assert data["totals"].balance == 7_300_000
        assert round(data["totals"].savings_rate, 4) == Decimal("52.1429")
        assert data["previous"].expense == 500_000
        assert data["expense_delta"] == 1240  # 6.7M vs 0.5M -> +1240%
        assert data["income_delta"] is None  # no income in October

    def test_people_ratio_relative_to_own_income(self, household):
        ana, juan = household
        people = {p.person: p for p in build_dashboard(NOV)["people"]}
        assert people[ana].expense == 3_000_000
        assert people[ana].spend_ratio == 30
        assert people[juan].expense == 3_700_000
        assert people[juan].spend_ratio == Decimal("92.5")
        assert people[ana].color == 1 and people[juan].color == 2

    def test_person_without_income_has_no_ratio(self, user, other_user, expense_category):
        tx(expense_category, other_user, "50000")
        people = {p.person: p for p in build_dashboard(NOV)["people"]}
        assert people[other_user].spend_ratio is None
        assert people[user].expense == 0  # active users always listed

    def test_categories_ranked_and_split_by_person(self, household, expense_category, transport):
        ana, juan = household
        categories = build_dashboard(NOV)["categories"]
        assert [c.name for c in categories] == ["Supermercado", "Transporte"]
        super_, transp = categories
        assert super_.total == 5_000_000
        assert super_.width == 100
        assert transp.width == pytest.approx(Decimal(34))  # 1.7M / 5M
        assert super_.share + transp.share == pytest.approx(Decimal(100))
        assert [(p.person, amount) for p, amount, _ in super_.parts] == [
            (ana, 2_000_000),
            (juan, 3_000_000),
        ]

    def test_trend_has_twelve_months_ending_with_selected(self, household):
        trend = build_dashboard(NOV)["trend"]
        assert len(trend) == 12
        assert trend[0].month == Month(2025, 12)
        assert trend[-1].month == NOV
        assert trend[-1].expense == 6_700_000
        assert trend[-2].expense == 500_000
        assert sum(t.expense for t in trend) == 7_200_000  # Nov 2025 excluded

    def test_empty_month(self, user):
        data = build_dashboard(NOV)
        assert data["totals"].balance == 0
        assert data["totals"].savings_rate is None
        assert data["categories"] == []


class TestHelpers:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [(0, 1), (7, 10), (14_000_000, 20_000_000), (23_000, 25_000), (400_000, 500_000)],
    )
    def test_nice_ceiling(self, value, expected):
        assert nice_ceiling(Decimal(value)) == expected

    def test_formatting(self):
        assert gs_compact(20_000_000) == "20 M"
        assert gs_compact(2_500_000) == "2,5 M"
        assert gs_compact(500_000) == "500 k"
        assert gs_compact(0) == "0"
        assert pct(Decimal("38.46")) == "38%"
        assert pct(None) == ""
        assert pct(Decimal("92.5")) == "93%"  # half up, not half to even


class TestView:
    def test_dashboard_without_parameters(self, client, user):
        """The bottom-bar link has no query string."""
        client.force_login(user)
        response = client.get(reverse("finance:home"))
        assert response.status_code == 200
        assert response.context["month"] == Month.current()

    def test_dashboard_renders_household(self, client, household):
        ana, _ = household
        client.force_login(ana)
        response = client.get(reverse("finance:home"), {"month": "2026-11"})
        assert response.status_code == 200
        text = response.text
        assert "Gs. 7.300.000" in text  # balance
        assert "92,5" not in text  # ratios are rounded
        assert "93%" in text and "30%" in text
        assert 'style="width: 92.50%"' in text  # CSS values are never localized
        assert "category=" in text  # category rows link to the filtered list
