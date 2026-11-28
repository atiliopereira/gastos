# gastos
App para controlar los gastos de la casa.

## Desarrollo

Requiere [uv](https://docs.astral.sh/uv/).

```bash
uv sync                       # crea .venv e instala dependencias (incluye dev)
cp .env.example .env          # y generar un SECRET_KEY
uv run manage.py migrate
uv run manage.py seed_categories
uv run manage.py createsuperuser
uv run manage.py runserver
```

- Tests: `uv run pytest`
- Lint/formato: `uv run ruff check . && uv run ruff format .`
- Agregar dependencias: `uv add <paquete>` (o `uv add --dev <paquete>`)
- Base de datos: SQLite por defecto; definir `DATABASE_URL` para usar Postgres.
