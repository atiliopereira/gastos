from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class Kind(models.TextChoices):
    INCOME = "income", "Ingreso"
    EXPENSE = "expense", "Gasto"


class Currency(models.TextChoices):
    PYG = "PYG", "Guaraní (PYG)"
    USD = "USD", "Dólar (USD)"
    BRL = "BRL", "Real (BRL)"
    ARS = "ARS", "Peso argentino (ARS)"


BASE_CURRENCY = Currency.PYG


class Category(models.Model):
    name = models.CharField("nombre", max_length=80)
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices)
    is_active = models.BooleanField(
        "activa", default=True, help_text="Las categorías inactivas no aparecen en el formulario."
    )

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"
        ordering = ["kind", "name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                "kind",
                name="unique_category_name_per_kind",
                violation_error_message="Ya existe una categoría con ese nombre para este tipo.",
            ),
        ]

    def __str__(self):
        return self.name


class Transaction(models.Model):
    date = models.DateField("fecha", default=timezone.localdate)
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices)
    category = models.ForeignKey(
        Category,
        verbose_name="categoría",
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    amount = models.DecimalField(
        "monto",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    currency = models.CharField(
        "moneda", max_length=3, choices=Currency.choices, default=BASE_CURRENCY
    )
    exchange_rate = models.DecimalField(
        "tipo de cambio",
        max_digits=14,
        decimal_places=4,
        default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.0001"))],
        help_text="Guaraníes por 1 unidad de la moneda.",
    )
    amount_pyg = models.DecimalField(
        "monto en Gs.", max_digits=18, decimal_places=0, editable=False
    )
    person = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="persona",
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    detail = models.CharField("detalle", max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="creado por",
        on_delete=models.PROTECT,
        related_name="created_transactions",
        editable=False,
    )
    created_at = models.DateTimeField("creado", auto_now_add=True)
    updated_at = models.DateTimeField("modificado", auto_now=True)

    class Meta:
        verbose_name = "movimiento"
        verbose_name_plural = "movimientos"
        ordering = ["-date", "-created_at"]
        indexes = [models.Index(fields=["date", "kind"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="amount_positive"),
            models.CheckConstraint(
                condition=models.Q(exchange_rate__gt=0), name="exchange_rate_positive"
            ),
            models.CheckConstraint(
                condition=~models.Q(currency=BASE_CURRENCY) | models.Q(exchange_rate=1),
                name="base_currency_rate_is_one",
            ),
        ]

    def __str__(self):
        return f"{self.date} · {self.get_kind_display()} · {self.category} · {self.amount_pyg} Gs."

    def save(self, *args, **kwargs):
        if self.currency == BASE_CURRENCY:
            self.exchange_rate = Decimal("1")
        self.amount_pyg = self.compute_amount_pyg()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = {*update_fields, "exchange_rate", "amount_pyg"}
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.currency == BASE_CURRENCY:
            self.exchange_rate = Decimal("1")
        if self.category_id and self.kind and self.category.kind != self.kind:
            raise ValidationError(
                {"category": "La categoría no corresponde al tipo de movimiento seleccionado."}
            )

    def compute_amount_pyg(self) -> Decimal:
        return (self.amount * self.exchange_rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
