from django.contrib import admin

from .models import Category, Transaction


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "kind", "is_active"]
    list_filter = ["kind", "is_active"]
    list_editable = ["is_active"]
    search_fields = ["name"]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["date", "kind", "category", "amount", "currency", "amount_pyg", "person"]
    list_filter = ["kind", "person", "currency", "category"]
    list_select_related = ["category", "person"]
    search_fields = ["detail", "category__name"]
    date_hierarchy = "date"
    readonly_fields = ["amount_pyg", "created_by", "created_at", "updated_at"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
