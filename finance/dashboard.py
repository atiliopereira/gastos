"""Dashboard calculations. All amounts are in guaraníes (Transaction.amount_pyg)."""

from dataclasses import dataclass, field
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Q, Sum
from django.db.models.functions import TruncMonth

from .models import Kind, Transaction
from .months import Month

PERSON_COLOR_SLOTS = 8  # categorical slots defined in app.css (--person-1 … --person-8)


def _sum(kind):
    return Sum("amount_pyg", filter=Q(kind=kind), default=Decimal(0))


def _pct(part, whole):
    return part / whole * 100 if whole else None


@dataclass
class PersonSummary:
    person: object
    color: int  # 1-based categorical slot, stable per person across months
    income: Decimal = Decimal(0)
    expense: Decimal = Decimal(0)

    @property
    def balance(self):
        return self.income - self.expense

    @property
    def spend_ratio(self):
        """Expenses as a percentage of the person's own income (None without income)."""
        return _pct(self.expense, self.income)


@dataclass
class CategoryRow:
    category_id: int
    name: str
    total: Decimal = Decimal(0)
    share: Decimal = Decimal(0)  # % of the month's expenses
    width: Decimal = Decimal(0)  # % of the largest category, for the bar length
    parts: list = field(default_factory=list)  # [(PersonSummary, amount, % of this row)]


@dataclass
class MonthTotals:
    month: Month
    income: Decimal = Decimal(0)
    expense: Decimal = Decimal(0)

    @property
    def balance(self):
        return self.income - self.expense

    @property
    def savings_rate(self):
        return _pct(self.balance, self.income)


def person_colors():
    """Assign each user a fixed color slot by creation order, so colors never move."""
    ids = get_user_model().objects.order_by("pk").values_list("pk", flat=True)
    return {pk: i % PERSON_COLOR_SLOTS + 1 for i, pk in enumerate(ids)}


def month_totals(month):
    totals = Transaction.objects.filter(date__range=(month.first_day, month.last_day)).aggregate(
        income=_sum(Kind.INCOME), expense=_sum(Kind.EXPENSE)
    )
    return MonthTotals(month, **totals)


def people_summary(month):
    """Income and expenses per person: every active user plus anyone with records."""
    User = get_user_model()
    colors = person_colors()
    rows = (
        Transaction.objects.filter(date__range=(month.first_day, month.last_day))
        .values("person")
        .annotate(income=_sum(Kind.INCOME), expense=_sum(Kind.EXPENSE))
    )
    by_person = {row["person"]: row for row in rows}
    users = User.objects.filter(Q(is_active=True) | Q(pk__in=by_person)).order_by("pk")
    people = []
    for user in users:
        row = by_person.get(user.pk, {})
        people.append(
            PersonSummary(
                person=user,
                color=colors[user.pk],
                income=row.get("income", Decimal(0)),
                expense=row.get("expense", Decimal(0)),
            )
        )
    return people


def category_breakdown(month, people):
    """Expense categories ranked by total, each split by person."""
    rows = (
        Transaction.objects.filter(date__range=(month.first_day, month.last_day), kind=Kind.EXPENSE)
        .values("category", "category__name", "person")
        .annotate(total=Sum("amount_pyg"))
    )
    people_by_pk = {p.person.pk: p for p in people}
    categories = {}
    for row in rows:
        cat = categories.setdefault(
            row["category"], CategoryRow(row["category"], row["category__name"])
        )
        cat.total += row["total"]
        cat.parts.append((people_by_pk[row["person"]], row["total"]))

    ranked = sorted(categories.values(), key=lambda c: (-c.total, c.name))
    grand_total = sum((c.total for c in ranked), Decimal(0))
    largest = ranked[0].total if ranked else Decimal(0)
    order = {p.person.pk: i for i, p in enumerate(people)}
    for cat in ranked:
        cat.share = _pct(cat.total, grand_total)
        cat.width = _pct(cat.total, largest)
        cat.parts = [
            (person, amount, _pct(amount, cat.total))
            for person, amount in sorted(cat.parts, key=lambda p: order[p[0].person.pk])
        ]
    return ranked


def monthly_trend(last_month, months=12):
    """Income and expenses for the `months` months ending with `last_month`."""
    first = last_month
    for _ in range(months - 1):
        first = first.previous()
    rows = (
        Transaction.objects.filter(date__range=(first.first_day, last_month.last_day))
        .annotate(month=TruncMonth("date"))
        .values("month")
        .annotate(income=_sum(Kind.INCOME), expense=_sum(Kind.EXPENSE))
    )
    by_month = {Month.of(row["month"]): row for row in rows}
    trend, current = [], first
    for _ in range(months):
        row = by_month.get(current, {})
        trend.append(
            MonthTotals(
                current,
                income=row.get("income", Decimal(0)),
                expense=row.get("expense", Decimal(0)),
            )
        )
        current = current.next()
    return trend


def nice_ceiling(value):
    """Round up to a clean axis maximum: 1, 2, 2.5 or 5 × 10^n."""
    if value <= 0:
        return Decimal(1)
    magnitude = Decimal(10) ** (len(str(int(value))) - 1)
    for step in (1, 2, Decimal("2.5"), 5, 10):
        if value <= step * magnitude:
            return step * magnitude
    return 10 * magnitude


def build_dashboard(month):
    people = people_summary(month)
    totals = month_totals(month)
    previous = month_totals(month.previous())
    trend = monthly_trend(month)
    axis_max = nice_ceiling(max([max(t.income, t.expense) for t in trend], default=0))
    for point in trend:
        point.income_height = _pct(point.income, axis_max) or 0
        point.expense_height = _pct(point.expense, axis_max) or 0
    return {
        "totals": totals,
        "previous": previous,
        "expense_delta": _pct(totals.expense - previous.expense, previous.expense),
        "income_delta": _pct(totals.income - previous.income, previous.income),
        "people": people,
        "categories": category_breakdown(month, people),
        "trend": trend,
        "axis_max": axis_max,
        "axis_ticks": [axis_max, axis_max / 2, Decimal(0)],
    }
