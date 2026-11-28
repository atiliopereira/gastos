"""Helpers for working with calendar months ("YYYY-MM")."""

from dataclasses import dataclass
from datetime import date, timedelta

from django.utils import timezone

MONTH_NAMES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]  # fmt: skip


@dataclass(frozen=True)
class Month:
    year: int
    month: int

    @classmethod
    def current(cls):
        today = timezone.localdate()
        return cls(today.year, today.month)

    @classmethod
    def of(cls, day: date):
        return cls(day.year, day.month)

    @classmethod
    def parse(cls, value, default=None):
        """Parse 'YYYY-MM'; fall back to `default` (or the current month) if invalid."""
        try:
            year, month = (int(part) for part in str(value).split("-"))
            if 1 <= month <= 12 and 1900 <= year <= 9999:
                return cls(year, month)
        except (TypeError, ValueError):
            pass
        return default or cls.current()

    @property
    def first_day(self):
        return date(self.year, self.month, 1)

    @property
    def last_day(self):
        return self.next().first_day - timedelta(days=1)

    def next(self):
        return Month(self.year + self.month // 12, self.month % 12 + 1)

    def previous(self):
        return Month(self.year - (self.month == 1), (self.month - 2) % 12 + 1)

    @property
    def name(self):
        return MONTH_NAMES[self.month - 1]

    @property
    def label(self):
        return f"{MONTH_NAMES[self.month - 1]} {self.year}"

    def __str__(self):
        return f"{self.year:04d}-{self.month:02d}"
