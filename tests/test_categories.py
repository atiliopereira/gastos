from decimal import Decimal

import pytest
from django.urls import reverse

from finance.models import Category, Kind, Transaction

pytestmark = pytest.mark.django_db


@pytest.fixture
def logged_in(client, user):
    client.force_login(user)
    return client


def use(category, user):
    Transaction.objects.create(
        kind=category.kind,
        category=category,
        amount=Decimal("1000"),
        person=user,
        created_by=user,
    )


class TestList:
    def test_shows_selected_kind_with_usage(
        self, logged_in, user, expense_category, income_category
    ):
        use(expense_category, user)
        Category.objects.create(name="Viejo", kind=Kind.EXPENSE, is_active=False)
        response = logged_in.get(reverse("finance:category_list"))
        assert response.context["kind"] == Kind.EXPENSE
        assert [c.name for c in response.context["active"]] == ["Supermercado"]
        assert response.context["active"][0].usage == 1
        assert [c.name for c in response.context["inactive"]] == ["Viejo"]
        assert "Sueldo" not in response.text

    def test_income_tab(self, logged_in, income_category):
        response = logged_in.get(reverse("finance:category_list"), {"kind": "income"})
        assert [c.name for c in response.context["active"]] == ["Sueldo"]


class TestCreate:
    def test_create_uses_kind_from_query(self, logged_in):
        response = logged_in.get(reverse("finance:category_create"), {"kind": "income"})
        assert response.context["form"].initial["kind"] == Kind.INCOME

    def test_create_normalizes_whitespace(self, logged_in):
        response = logged_in.post(
            reverse("finance:category_create"),
            {"kind": "expense", "name": "  Mascotas   y  vet ", "is_active": "on"},
        )
        category = Category.objects.get()
        assert category.name == "Mascotas y vet"
        assert response.url == reverse("finance:category_list") + "?kind=expense"

    def test_duplicate_name_is_a_field_error(self, logged_in, expense_category):
        response = logged_in.post(
            reverse("finance:category_create"),
            {"kind": "expense", "name": "SUPERMERCADO", "is_active": "on"},
        )
        form = response.context["form"]
        assert list(form.errors) == ["name"]
        assert Category.objects.count() == 1

    def test_same_name_other_kind_is_fine(self, logged_in, expense_category):
        logged_in.post(
            reverse("finance:category_create"),
            {"kind": "income", "name": "Supermercado", "is_active": "on"},
        )
        assert Category.objects.count() == 2


class TestUpdate:
    def test_rename_and_deactivate(self, logged_in, expense_category):
        logged_in.post(
            reverse("finance:category_update", args=[expense_category.pk]),
            {"kind": "expense", "name": "Súper"},
        )
        expense_category.refresh_from_db()
        assert expense_category.name == "Súper"
        assert expense_category.is_active is False

    def test_kind_locked_when_in_use(self, logged_in, user, expense_category):
        use(expense_category, user)
        logged_in.post(
            reverse("finance:category_update", args=[expense_category.pk]),
            {"kind": "income", "name": "Supermercado", "is_active": "on"},
        )
        expense_category.refresh_from_db()
        assert expense_category.kind == Kind.EXPENSE

    def test_kind_editable_when_unused(self, logged_in, expense_category):
        logged_in.post(
            reverse("finance:category_update", args=[expense_category.pk]),
            {"kind": "income", "name": "Supermercado", "is_active": "on"},
        )
        expense_category.refresh_from_db()
        assert expense_category.kind == Kind.INCOME


class TestDelete:
    def test_delete_unused(self, logged_in, expense_category):
        logged_in.post(reverse("finance:category_delete", args=[expense_category.pk]))
        assert not Category.objects.exists()

    def test_delete_in_use_is_refused(self, logged_in, user, expense_category):
        use(expense_category, user)
        response = logged_in.post(reverse("finance:category_delete", args=[expense_category.pk]))
        assert Category.objects.exists()
        assert response.url == reverse("finance:category_update", args=[expense_category.pk])
