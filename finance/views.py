from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views.decorators.http import require_GET
from django.views.generic import CreateView, DeleteView, UpdateView

from .dashboard import build_dashboard
from .forms import CategoryForm, TransactionFilterForm, TransactionForm, categories_for
from .models import BASE_CURRENCY, Category, Kind, Transaction
from .months import Month


def home(request):
    month = Month.parse(request.GET.get("month"))
    return render(
        request,
        "finance/dashboard.html",
        {
            "month": month,
            "prev_url": f"?month={month.previous()}",
            "next_url": f"?month={month.next()}",
            **build_dashboard(month),
        },
    )


def transaction_list(request):
    filter_form = TransactionFilterForm(request.GET)
    filter_form.is_valid()  # all fields optional; invalid values are simply ignored
    month = Month.parse(request.GET.get("month"))

    transactions = Transaction.objects.filter(
        date__range=(month.first_day, month.last_day)
    ).select_related("category", "person")
    transactions = filter_form.filter(transactions)

    totals = transactions.aggregate(
        income=Sum("amount_pyg", filter=Q(kind=Kind.INCOME), default=0),
        expense=Sum("amount_pyg", filter=Q(kind=Kind.EXPENSE), default=0),
        count=Count("pk"),
    )
    totals["balance"] = totals["income"] - totals["expense"]

    query = request.GET.copy()
    query.pop("page", None)

    def month_url(target):
        query["month"] = str(target)
        return f"?{query.urlencode()}"

    return render(
        request,
        "finance/transaction_list.html",
        {
            "transactions": transactions,
            "totals": totals,
            "month": month,
            "prev_url": month_url(month.previous()),
            "next_url": month_url(month.next()),
            "filter_form": filter_form,
            "active_filters": filter_form.active_count(),
            "current_url": request.get_full_path(),
        },
    )


@require_GET
def category_options(request):
    """HTMX endpoint: <option>s for the category select of the selected kind."""
    kind = request.GET.get("kind")
    if kind not in Kind.values:
        kind = Kind.EXPENSE
    return render(
        request, "finance/partials/category_options.html", {"categories": categories_for(kind)}
    )


def last_exchange_rates():
    rates = {}
    recent = (
        Transaction.objects.exclude(currency=BASE_CURRENCY)
        .order_by("-date", "-created_at")
        .values_list("currency", "exchange_rate")
    )
    for currency, rate in recent[:200]:
        rates.setdefault(currency, str(rate.normalize()))
    return rates


class TransactionFormMixin:
    model = Transaction
    form_class = TransactionForm
    template_name = "finance/transaction_form.html"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            next_url=self.get_next_url(), last_rates=last_exchange_rates(), **kwargs
        )

    def get_next_url(self):
        candidate = self.request.POST.get("next") or self.request.GET.get("next")
        if candidate and url_has_allowed_host_and_scheme(
            candidate, allowed_hosts={self.request.get_host()}
        ):
            return candidate
        return None

    def get_success_url(self):
        return self.get_next_url() or (
            f"{reverse('finance:transaction_list')}?month={Month.of(self.object.date)}"
        )


class TransactionCreateView(TransactionFormMixin, CreateView):
    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Movimiento guardado.")
        if "save_another" in self.request.POST:
            url = reverse("finance:transaction_create")
            if next_url := self.get_next_url():
                url += "?" + urlencode({"next": next_url})
            return redirect(url)
        return response


class TransactionUpdateView(TransactionFormMixin, UpdateView):
    def form_valid(self, form):
        messages.success(self.request, "Cambios guardados.")
        return super().form_valid(form)


class TransactionDeleteView(DeleteView):
    model = Transaction
    template_name = "finance/transaction_confirm_delete.html"
    success_url = reverse_lazy("finance:transaction_list")

    def get_success_url(self):
        return f"{self.success_url}?month={Month.of(self.object.date)}"

    def form_valid(self, form):
        messages.success(self.request, "Movimiento eliminado.")
        return super().form_valid(form)


# --- Categories -------------------------------------------------------------


def category_list(request):
    kind = request.GET.get("kind")
    if kind not in Kind.values:
        kind = Kind.EXPENSE
    categories = (
        Category.objects.filter(kind=kind)
        .annotate(usage=Count("transactions"))
        .order_by("-is_active", "name")
    )
    return render(
        request,
        "finance/category_list.html",
        {
            "kind": kind,
            "kinds": [(Kind.EXPENSE, "Gastos"), (Kind.INCOME, "Ingresos")],
            "active": [c for c in categories if c.is_active],
            "inactive": [c for c in categories if not c.is_active],
        },
    )


class CategoryFormMixin:
    model = Category
    form_class = CategoryForm
    template_name = "finance/category_form.html"

    def get_success_url(self):
        return f"{reverse('finance:category_list')}?kind={self.object.kind}"


class CategoryCreateView(CategoryFormMixin, CreateView):
    def get_initial(self):
        kind = self.request.GET.get("kind")
        return {"kind": kind if kind in Kind.values else Kind.EXPENSE}

    def form_valid(self, form):
        messages.success(self.request, "Categoría creada.")
        return super().form_valid(form)


class CategoryUpdateView(CategoryFormMixin, UpdateView):
    def get_context_data(self, **kwargs):
        return super().get_context_data(usage=self.object.transactions.count(), **kwargs)

    def form_valid(self, form):
        messages.success(self.request, "Cambios guardados.")
        return super().form_valid(form)


class CategoryDeleteView(DeleteView):
    model = Category
    template_name = "finance/category_confirm_delete.html"

    def get_success_url(self):
        return f"{reverse('finance:category_list')}?kind={self.object.kind}"

    def form_valid(self, form):
        if self.object.transactions.exists():
            messages.error(
                self.request,
                "La categoría tiene movimientos: desactivala en lugar de eliminarla.",
            )
            return redirect("finance:category_update", pk=self.object.pk)
        messages.success(self.request, "Categoría eliminada.")
        return super().form_valid(form)
