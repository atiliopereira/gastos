import pytest
from django.contrib.auth import get_user_model

from finance.models import Category, Kind


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(username="ana", password="x")


@pytest.fixture
def other_user(db):
    return get_user_model().objects.create_user(username="juan", password="x")


@pytest.fixture
def expense_category(db):
    return Category.objects.create(name="Supermercado", kind=Kind.EXPENSE)


@pytest.fixture
def income_category(db):
    return Category.objects.create(name="Sueldo", kind=Kind.INCOME)
