from decimal import Decimal

from django import template
from django.utils.formats import number_format

from finance.models import BASE_CURRENCY

register = template.Library()


@register.filter
def gs(value):
    """Format an amount in guaraníes: 1250000 -> 'Gs. 1.250.000'."""
    if value in (None, ""):
        return ""
    return f"Gs. {number_format(Decimal(value), 0, force_grouping=True)}"


@register.filter
def money(value, currency):
    """Format an amount in its own currency: PYG without decimals, others with 2."""
    if value in (None, ""):
        return ""
    if currency == BASE_CURRENCY:
        return gs(value)
    return f"{currency} {number_format(Decimal(value), 2, force_grouping=True)}"


@register.filter
def initial(user):
    name = user.first_name or user.username
    return name[:1].upper()
