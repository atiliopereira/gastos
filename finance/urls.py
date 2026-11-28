from django.urls import path

from . import views

app_name = "finance"

urlpatterns = [
    path("", views.home, name="home"),
    path("movimientos/", views.transaction_list, name="transaction_list"),
    path("movimientos/nuevo/", views.TransactionCreateView.as_view(), name="transaction_create"),
    path(
        "movimientos/<int:pk>/editar/",
        views.TransactionUpdateView.as_view(),
        name="transaction_update",
    ),
    path(
        "movimientos/<int:pk>/eliminar/",
        views.TransactionDeleteView.as_view(),
        name="transaction_delete",
    ),
    path("movimientos/categorias/", views.category_options, name="category_options"),
    path("categorias/", views.category_list, name="category_list"),
]
