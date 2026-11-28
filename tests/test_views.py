from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from finance.models import Category, Currency, Kind, Transaction

pytestmark = pytest.mark.django_db


@pytest.fixture
def logged_in(client, user):
    client.force_login(user)
    return client


def make_tx(category, person, **kwargs):
    defaults = {
        "kind": category.kind,
        "amount": Decimal("100000"),
        "created_by": person,
        "date": date(2026, 11, 10),
    }
    return Transaction.objects.create(category=category, person=person, **{**defaults, **kwargs})


def form_data(category, person, **overrides):
    return {
        "kind": category.kind,
        "amount": "150000",
        "currency": Currency.PYG,
        "exchange_rate": "",
        "category": category.pk,
        "date": "2026-11-15",
        "person": person.pk,
        "detail": "",
        **overrides,
    }


class TestAuth:
    @pytest.mark.parametrize(
        "name", ["finance:home", "finance:transaction_list", "finance:transaction_create"]
    )
    def test_pages_require_login(self, client, name):
        response = client.get(reverse(name))
        assert response.status_code == 302
        assert response.url.startswith(reverse("login"))

    def test_login_page_renders(self, client):
        response = client.get(reverse("login"))
        assert response.status_code == 200
        assert "Ingresar" in response.text

    def test_logout_requires_post_and_logs_out(self, logged_in):
        response = logged_in.post(reverse("logout"))
        assert response.status_code == 302
        assert logged_in.get(reverse("finance:home")).status_code == 302


class TestCreate:
    def test_form_defaults(self, logged_in, user, expense_category, income_category):
        response = logged_in.get(reverse("finance:transaction_create"))
        form = response.context["form"]
        assert form.initial["kind"] == Kind.EXPENSE
        assert form.initial["person"] == user.pk
        assert list(form.fields["category"].queryset) == [expense_category]
        assert form.fields["category"].empty_label == ""

    def test_creates_with_created_by_and_redirects_to_month(
        self, logged_in, user, other_user, expense_category
    ):
        response = logged_in.post(
            reverse("finance:transaction_create"), form_data(expense_category, other_user)
        )
        tx = Transaction.objects.get()
        assert tx.person == other_user
        assert tx.created_by == user
        assert tx.amount_pyg == Decimal("150000")
        assert response.url == reverse("finance:transaction_list") + "?month=2026-11"

    def test_foreign_currency_requires_rate(self, logged_in, user, expense_category):
        data = form_data(expense_category, user, currency=Currency.USD)
        response = logged_in.post(reverse("finance:transaction_create"), data)
        assert response.status_code == 200
        assert "exchange_rate" in response.context["form"].errors
        assert not Transaction.objects.exists()

    def test_foreign_currency_is_converted(self, logged_in, user, expense_category):
        data = form_data(
            expense_category, user, currency=Currency.USD, amount="20", exchange_rate="7300"
        )
        logged_in.post(reverse("finance:transaction_create"), data)
        assert Transaction.objects.get().amount_pyg == Decimal("146000")

    def test_rejects_category_of_other_kind(self, logged_in, user, income_category):
        data = form_data(income_category, user, kind=Kind.EXPENSE)
        response = logged_in.post(reverse("finance:transaction_create"), data)
        assert "category" in response.context["form"].errors

    def test_inactive_category_not_offered(self, logged_in, expense_category):
        Category.objects.create(name="Viejo", kind=Kind.EXPENSE, is_active=False)
        response = logged_in.get(reverse("finance:transaction_create"))
        assert list(response.context["form"].fields["category"].queryset) == [expense_category]

    def test_save_another_returns_to_empty_form(self, logged_in, user, expense_category):
        data = form_data(expense_category, user, save_another="")
        response = logged_in.post(reverse("finance:transaction_create"), data)
        assert response.url == reverse("finance:transaction_create")

    def test_next_must_be_local(self, logged_in, user, expense_category):
        data = form_data(expense_category, user, next="https://evil.example/")
        response = logged_in.post(reverse("finance:transaction_create"), data)
        assert response.url.startswith(reverse("finance:transaction_list"))

    def test_last_rate_is_offered(self, logged_in, user, expense_category):
        make_tx(expense_category, user, currency=Currency.BRL, exchange_rate=Decimal("1350.5"))
        response = logged_in.get(reverse("finance:transaction_create"))
        assert response.context["last_rates"] == {"BRL": "1350.5"}


class TestCategoryOptions:
    def test_returns_options_for_kind(self, logged_in, expense_category, income_category):
        response = logged_in.get(reverse("finance:category_options"), {"kind": Kind.INCOME})
        assert "Sueldo" in response.text
        assert "Supermercado" not in response.text


class TestUpdateDelete:
    def test_edit_keeps_inactive_category(self, logged_in, user, expense_category):
        tx = make_tx(expense_category, user)
        expense_category.is_active = False
        expense_category.save()
        response = logged_in.get(reverse("finance:transaction_update", args=[tx.pk]))
        assert expense_category in response.context["form"].fields["category"].queryset

    def test_edit_updates_and_follows_next(self, logged_in, user, expense_category):
        tx = make_tx(expense_category, user)
        data = form_data(expense_category, user, amount="5000", next="/movimientos/?kind=expense")
        response = logged_in.post(reverse("finance:transaction_update", args=[tx.pk]), data)
        tx.refresh_from_db()
        assert tx.amount_pyg == Decimal("5000")
        assert response.url == "/movimientos/?kind=expense"

    def test_delete(self, logged_in, user, expense_category):
        tx = make_tx(expense_category, user)
        response = logged_in.post(reverse("finance:transaction_delete", args=[tx.pk]))
        assert not Transaction.objects.exists()
        assert response.url.endswith("?month=2026-11")


class TestList:
    def test_without_query_string_shows_current_month(self, logged_in, user, expense_category):
        """Regression: the bottom-bar link has no parameters and used to crash."""
        response = logged_in.get(reverse("finance:transaction_list"))
        assert response.status_code == 200
        assert response.context["active_filters"] == 0

    def test_filters_by_month_and_totals(
        self, logged_in, user, other_user, expense_category, income_category
    ):
        make_tx(income_category, user, amount=Decimal("5000000"))
        make_tx(expense_category, user, amount=Decimal("1200000"))
        make_tx(expense_category, other_user, amount=Decimal("300000"))
        make_tx(expense_category, user, amount=Decimal("999"), date=date(2026, 10, 31))

        response = logged_in.get(reverse("finance:transaction_list"), {"month": "2026-11"})
        totals = response.context["totals"]
        assert totals["income"] == 5000000
        assert totals["expense"] == 1500000
        assert totals["balance"] == 3500000
        assert totals["count"] == 3
        assert "Gs. 5.000.000" in response.text

    def test_filters_by_person_and_kind(self, logged_in, user, other_user, expense_category):
        make_tx(expense_category, user)
        make_tx(expense_category, other_user)
        response = logged_in.get(
            reverse("finance:transaction_list"),
            {"month": "2026-11", "person": other_user.pk, "kind": Kind.EXPENSE},
        )
        assert [t.person for t in response.context["transactions"]] == [other_user]
        assert response.context["active_filters"] == 2

    def test_invalid_month_falls_back_to_current(self, logged_in):
        response = logged_in.get(reverse("finance:transaction_list"), {"month": "nope"})
        assert response.status_code == 200

    def test_month_navigation_keeps_filters(self, logged_in, user):
        response = logged_in.get(
            reverse("finance:transaction_list"), {"month": "2026-01", "kind": "expense"}
        )
        assert response.context["prev_url"] == "?month=2025-12&kind=expense"
        assert response.context["next_url"] == "?month=2026-02&kind=expense"


def test_edit_form_shows_plain_decimals(logged_in, user, expense_category):
    tx = make_tx(
        expense_category,
        user,
        amount=Decimal("35.50"),
        currency=Currency.USD,
        exchange_rate=Decimal("7310"),
    )
    form = logged_in.get(reverse("finance:transaction_update", args=[tx.pk])).context["form"]
    assert form["amount"].value() == "35.5"
    assert form["exchange_rate"].value() == "7310"


def test_pages_link_web_app_manifest(client):
    """The login page (first page on a phone) must offer the home-screen install."""
    text = client.get(reverse("login")).text
    assert 'rel="manifest"' in text
    assert 'rel="apple-touch-icon"' in text
