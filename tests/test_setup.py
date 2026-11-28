import pytest
from django.conf import settings
from django.contrib.auth import get_user_model


def test_custom_user_model_is_active():
    assert settings.AUTH_USER_MODEL == "accounts.User"


@pytest.mark.django_db
def test_user_str_prefers_full_name():
    User = get_user_model()
    assert str(User(username="ana")) == "ana"
    assert str(User(username="ana", first_name="Ana", last_name="Gómez")) == "Ana Gómez"


@pytest.mark.django_db
def test_admin_requires_login(client):
    response = client.get("/admin/")
    assert response.status_code == 302
