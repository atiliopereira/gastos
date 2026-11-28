# gastos
App para controlar los gastos de la casa.

## Desarrollo

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env          # y generar un SECRET_KEY
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

- Tests: `.venv/bin/pytest`
- Lint/formato: `.venv/bin/ruff check . && .venv/bin/ruff format .`
- Base de datos: SQLite por defecto; definir `DATABASE_URL` para usar Postgres.
