from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.urls import reverse

from .models import BASE_CURRENCY, Category, Currency, Kind, Transaction


def categories_for(kind, include=None):
    """Active categories of a kind, plus `include` (an already-assigned category)."""
    condition = Q(is_active=True)
    if include is not None:
        condition |= Q(pk=include.pk)
    return Category.objects.filter(condition, kind=kind).order_by("name")


def plain_decimal(value):
    """Decimal without trailing zeros or exponent: 7310.0000 -> '7310', 35.50 -> '35.5'."""
    if value is None:
        return None
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def household_users():
    return get_user_model().objects.filter(is_active=True).order_by("first_name", "username")


class PersonChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.first_name or obj.username


class TransactionForm(forms.ModelForm):
    person = PersonChoiceField(queryset=household_users(), label="Persona", empty_label=None)
    exchange_rate = forms.DecimalField(
        label="Tipo de cambio",
        required=False,
        max_digits=14,
        decimal_places=4,
        min_value=Decimal("0.0001"),
        help_text="Guaraníes por 1 unidad de la moneda.",
        widget=forms.NumberInput(attrs={"inputmode": "decimal", "step": "any"}),
    )

    class Meta:
        model = Transaction
        fields = [
            "kind",
            "amount",
            "currency",
            "exchange_rate",
            "category",
            "date",
            "person",
            "detail",
        ]
        widgets = {
            "kind": forms.RadioSelect,
            "amount": forms.NumberInput(attrs={"inputmode": "decimal", "step": "any"}),
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "detail": forms.TextInput(attrs={"autocomplete": "off"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = household_users()
        self.fields["kind"].choices = Kind.choices  # no empty "---------" option
        self.fields["currency"].choices = [(c, c) for c in Currency.values]  # short for phones
        self.fields["category"].empty_label = ""  # force an explicit choice
        if not self.instance.pk:
            self.initial.setdefault("kind", Kind.EXPENSE)
            if user is not None:
                self.initial.setdefault("person", user.pk)
        if self.instance.pk:
            self.initial["amount"] = plain_decimal(self.instance.amount)
            self.initial["exchange_rate"] = (
                None
                if self.instance.currency == BASE_CURRENCY
                else plain_decimal(self.instance.exchange_rate)
            )
        for field in self.fields.values():
            if not isinstance(field.widget, (forms.Select, forms.RadioSelect)):
                field.widget.attrs.setdefault("placeholder", " ")  # Material floating labels
        self.fields["kind"].widget.attrs.update(
            {
                "hx-get": reverse("finance:category_options"),
                "hx-target": "#id_category",
                "hx-trigger": "change",
            }
        )
        current = self.instance.category if self.instance.category_id else None
        self.fields["category"].queryset = categories_for(self.selected_kind(), include=current)

    def selected_kind(self):
        if self.is_bound:
            kind = self.data.get(self.add_prefix("kind"))
            if kind in Kind.values:
                return kind
        return self.initial.get("kind") or self.instance.kind or Kind.EXPENSE

    def clean(self):
        cleaned = super().clean()
        currency = cleaned.get("currency")
        if currency == BASE_CURRENCY:
            cleaned["exchange_rate"] = Decimal("1")
        elif currency in Currency.values and not cleaned.get("exchange_rate"):
            self.add_error("exchange_rate", "Ingresá el tipo de cambio para esta moneda.")
        return cleaned


class TransactionFilterForm(forms.Form):
    month = forms.CharField(required=False, widget=forms.HiddenInput)
    person = PersonChoiceField(
        queryset=household_users(), required=False, label="Persona", empty_label="Todos"
    )
    kind = forms.ChoiceField(choices=[("", "Todos"), *Kind.choices], required=False, label="Tipo")
    category = forms.ModelChoiceField(
        queryset=Category.objects.order_by("kind", "name"),
        required=False,
        label="Categoría",
        empty_label="Todas",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = household_users()

    def filter(self, queryset):
        data = self.cleaned_data
        if data.get("person"):
            queryset = queryset.filter(person=data["person"])
        if data.get("kind"):
            queryset = queryset.filter(kind=data["kind"])
        if data.get("category"):
            queryset = queryset.filter(category=data["category"])
        return queryset

    def active_count(self):
        return sum(1 for f in ("person", "kind", "category") if self.cleaned_data.get(f))


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["kind", "name", "is_active"]
        widgets = {
            "kind": forms.RadioSelect,
            "name": forms.TextInput(attrs={"placeholder": " ", "autocomplete": "off"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = Kind.choices
        self.in_use = bool(self.instance.pk) and self.instance.transactions.exists()
        if self.in_use:
            # Existing records must keep a category of their own kind.
            kind = self.fields["kind"]
            kind.disabled = True
            kind.help_text = "No se puede cambiar: la categoría ya tiene movimientos."

    def clean(self):
        cleaned = super().clean()
        name, kind = cleaned.get("name"), cleaned.get("kind")
        if name and kind:
            duplicates = Category.objects.filter(kind=kind, name__iexact=name.strip())
            if duplicates.exclude(pk=self.instance.pk).exists():
                self.add_error("name", "Ya existe una categoría con ese nombre para este tipo.")
        return cleaned

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())
