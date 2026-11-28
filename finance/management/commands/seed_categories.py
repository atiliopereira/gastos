from django.core.management.base import BaseCommand

from finance.models import Category, Kind

DEFAULT_CATEGORIES = {
    Kind.INCOME: ["Sueldo"],
    Kind.EXPENSE: [
        "Supermercado",
        "Gastos del hogar",
        "Servicios",
        "Transporte",
        "Salud",
        "Ocio",
    ],
}


class Command(BaseCommand):
    help = "Crea las categorías iniciales (no duplica las existentes)."

    def handle(self, *args, **options):
        created = 0
        for kind, names in DEFAULT_CATEGORIES.items():
            for name in names:
                if not Category.objects.filter(kind=kind, name__iexact=name).exists():
                    Category.objects.create(kind=kind, name=name)
                    created += 1
        self.stdout.write(self.style.SUCCESS(f"Categorías creadas: {created}"))
