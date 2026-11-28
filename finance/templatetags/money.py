from decimal import ROUND_HALF_UP, Decimal

from django import template
from django.utils.formats import number_format

from finance.models import BASE_CURRENCY

register = template.Library()


def _round(value, decimals=0):
    """Round half up (number_format alone rounds half to even: 92.5 -> 92)."""
    return Decimal(value).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


@register.filter
def gs(value):
    """Format an amount in guaraníes: 1250000 -> 'Gs. 1.250.000'."""
    if value in (None, ""):
        return ""
    return f"Gs. {number_format(_round(value), 0, force_grouping=True)}"


@register.filter
def money(value, currency):
    """Format an amount in its own currency: PYG without decimals, others with 2."""
    if value in (None, ""):
        return ""
    if currency == BASE_CURRENCY:
        return gs(value)
    return f"{currency} {number_format(_round(value, 2), 2, force_grouping=True)}"


@register.filter
def initial(user):
    name = user.first_name or user.username
    return name[:1].upper()


@register.filter
def pct(value, decimals=0):
    """38.46 -> '38%'. Empty for None (e.g. a ratio without income)."""
    if value is None or value == "":
        return ""
    return f"{number_format(_round(value, int(decimals)), int(decimals))}%"


@register.filter
def gs_compact(value):
    """Short axis labels: 20000000 -> '20 M', 2500000 -> '2,5 M', 500000 -> '500 k'."""
    value = Decimal(value or 0)
    for size, suffix in ((Decimal(10**6), "M"), (Decimal(10**3), "k")):
        if abs(value) >= size:
            scaled = value / size
            decimals = 0 if scaled == scaled.to_integral_value() else 1
            return f"{number_format(scaled, decimals)} {suffix}"
    return number_format(value, 0)
