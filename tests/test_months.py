from datetime import date

from finance.months import Month


def test_navigation_across_year_boundaries():
    assert Month(2026, 12).next() == Month(2027, 1)
    assert Month(2026, 1).previous() == Month(2025, 12)
    assert Month(2026, 6).next() == Month(2026, 7)


def test_bounds_and_label():
    m = Month(2028, 2)
    assert m.first_day == date(2028, 2, 1)
    assert m.last_day == date(2028, 2, 29)
    assert m.label == "Febrero 2028"
    assert str(m) == "2028-02"


def test_parse():
    assert Month.parse("2026-03") == Month(2026, 3)
    assert Month.parse("2026-13", default=Month(2000, 1)) == Month(2000, 1)
    assert Month.parse(None, default=Month(2000, 1)) == Month(2000, 1)
