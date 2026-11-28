from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from finance.models import Category, Currency, Kind, Transaction

pytestmark = pytest.mark.django_db


def make_tx(category, person, **kwargs):
    defaults = {"kind": category.kind, "amount": Decimal("100000"), "created_by": person}
    return Transaction.objects.create(category=category, person=person, **{**defaults, **kwargs})


class TestAmountPyg:
    def test_base_currency_uses_amount_as_is(self, expense_category, user):
        tx = make_tx(expense_category, user, amount=Decimal("150000"))
        assert tx.amount_pyg == Decimal("150000")
        assert tx.exchange_rate == 1

    def test_base_currency_forces_rate_to_one(self, expense_category, user):
        tx = make_tx(expense_category, user, amount=Decimal("1000"), exchange_rate=Decimal("7300"))
        assert tx.exchange_rate == 1
        assert tx.amount_pyg == Decimal("1000")

    def test_foreign_currency_is_converted_and_rounded(self, expense_category, user):
        tx = make_tx(
            expense_category,
            user,
            amount=Decimal("12.35"),
            currency=Currency.USD,
            exchange_rate=Decimal("7310.5"),
        )
        # 12.35 * 7310.5 = 90284.675 -> rounds half up to whole guaraníes
        assert tx.amount_pyg == Decimal("90285")

    def test_recomputed_on_update(self, expense_category, user):
        tx = make_tx(expense_category, user, currency=Currency.BRL, exchange_rate=Decimal("1300"))
        tx.amount = Decimal("10")
        tx.save(update_fields=["amount"])
        tx.refresh_from_db()
        assert tx.amount_pyg == Decimal("13000")


class TestValidation:
    def test_category_must_match_kind(self, income_category, user):
        tx = Transaction(
            kind=Kind.EXPENSE,
            category=income_category,
            amount=Decimal("1"),
            person=user,
            created_by=user,
        )
        with pytest.raises(ValidationError) as exc:
            tx.full_clean()
        assert "category" in exc.value.message_dict

    def test_amount_must_be_positive(self, expense_category, user):
        tx = Transaction(
            kind=Kind.EXPENSE,
            category=expense_category,
            amount=Decimal("0"),
            person=user,
            created_by=user,
        )
        with pytest.raises(ValidationError) as exc:
            tx.full_clean()
        assert "amount" in exc.value.message_dict

    def test_category_in_use_cannot_be_deleted(self, expense_category, user):
        make_tx(expense_category, user)
        with pytest.raises(ProtectedError):
            expense_category.delete()


class TestCategory:
    def test_name_unique_per_kind_case_insensitive(self, expense_category):
        with pytest.raises(IntegrityError), transaction.atomic():
            Category.objects.create(name="supermercado", kind=Kind.EXPENSE)

    def test_same_name_allowed_for_other_kind(self, expense_category):
        Category.objects.create(name="Supermercado", kind=Kind.INCOME)

    def test_seed_command_is_idempotent(self):
        call_command("seed_categories")
        call_command("seed_categories")
        names = set(Category.objects.values_list("name", flat=True))
        assert "Gastos del hogar" in names
        assert "Alquiler" not in names
        assert Category.objects.count() == 7
