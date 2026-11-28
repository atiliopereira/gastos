# gastos
App para controlar los ingresos y gastos de la casa. Pensada para usarse desde el celular.

- **Movimientos:** ingresos y gastos con fecha, categoría, monto, moneda (PYG, USD, BRL, ARS)
  y persona. Los montos en otra moneda se convierten a guaraníes con el tipo de cambio que se
  carga en cada movimiento.
- **Categorías:** se crean, renombran y desactivan desde la app.
- **Inicio:** balance del mes, quién gasta más en proporción a sus ingresos, gastos por
  categoría y la evolución de los últimos 12 meses.

## Puesta en marcha

Requiere [uv](https://docs.astral.sh/uv/).

```bash
uv sync                               # crea .venv e instala dependencias
cp .env.example .env                  # y generar un SECRET_KEY (ver el archivo)
uv run manage.py migrate
uv run manage.py seed_categories      # categorías iniciales
uv run manage.py createsuperuser      # una cuenta por persona
uv run manage.py runserver
```

Cada persona necesita su propia cuenta. Completá el **nombre** (desde `/admin/` → Usuarios),
porque es el que se muestra en la app y en el inicio; si está vacío se usa el usuario.
Los colores de cada persona en los gráficos siguen el orden en que se crearon las cuentas.

## Usarla desde el celular

1. En `.env`, agregá la IP de la computadora en la red local a `ALLOWED_HOSTS`,
   por ejemplo `ALLOWED_HOSTS=localhost,127.0.0.1,192.168.0.10`.
2. Iniciá el servidor escuchando en la red: `uv run manage.py runserver 0.0.0.0:8000`.
3. En el celular (misma red Wi-Fi) abrí `http://192.168.0.10:8000`.
4. Para tenerla como app: en Chrome (Android) menú ⋮ → **Agregar a la pantalla principal**;
   en Safari (iPhone) botón Compartir → **Agregar a inicio**.

`runserver` es solo para desarrollo o uso en casa. Para publicarla en internet hace falta un
servidor de aplicaciones, `DEBUG=False`, HTTPS y archivos estáticos servidos con
`collectstatic`.

## Desarrollo

- Tests: `uv run pytest`
- Lint/formato: `uv run ruff check . && uv run ruff format .`
- Agregar dependencias: `uv add <paquete>` (o `uv add --dev <paquete>`)
- Base de datos: SQLite por defecto; definir `DATABASE_URL` para usar Postgres.
- Librerías de interfaz incluidas en el repo (sin CDN ni build): BeerCSS 5.0.3 (Material
  Design 3) y htmx 2.0.11, en `static/vendor/`.
