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

`runserver` es solo para desarrollo o uso en casa. Para publicarla en internet, ver
[Despliegue en un servidor](#despliegue-en-un-servidor).

## Despliegue en un servidor

Probado en Ubuntu con nginx, gunicorn activado por un socket de systemd y un subdominio por app.
En los ejemplos, reemplazá `<usuario>` por el usuario del servidor y `gastos.example.com` por el
subdominio (con un registro DNS **A** apuntando a la IP del servidor).

### 1. Código y dependencias

```bash
sudo apt install -y git nginx sqlite3
curl -LsSf https://astral.sh/uv/install.sh | sh     # instala uv en ~/.local/bin
mkdir -p ~/webapps && cd ~/webapps
git clone https://github.com/atiliopereira/gastos.git   # HTTPS: no necesita clave SSH
cd gastos
uv sync --no-dev
```

### 2. Configuración (`.env`)

```ini
SECRET_KEY=<generar con el comando de .env.example>
DEBUG=False
ALLOWED_HOSTS=gastos.example.com
CSRF_TRUSTED_ORIGINS=https://gastos.example.com
```

No definas `STATIC_ROOT`: por defecto los estáticos van a `~/webapps/gastos/staticfiles`, que es
donde los busca nginx.

```bash
uv run manage.py migrate
uv run manage.py seed_categories
uv run manage.py createsuperuser
uv run manage.py collectstatic --noinput
```

### 3. gunicorn con systemd

`/etc/systemd/system/gastos.socket`:

```ini
[Unit]
Description=gastos gunicorn socket

[Socket]
ListenStream=/run/gastos.sock

[Install]
WantedBy=sockets.target
```

`/etc/systemd/system/gastos.service`:

```ini
[Unit]
Description=gastos gunicorn daemon
Requires=gastos.socket
After=network.target

[Service]
User=<usuario>
Group=www-data
WorkingDirectory=/home/<usuario>/webapps/gastos
ExecStart=/home/<usuario>/webapps/gastos/.venv/bin/gunicorn --workers 2 --bind unix:/run/gastos.sock config.wsgi:application
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now gastos.socket
# Debe responder 400 (localhost no está en ALLOWED_HOSTS): significa que gunicorn funciona.
curl --unix-socket /run/gastos.sock -s -o /dev/null -w "%{http_code}\n" http://localhost/cuenta/ingresar/
```

### 4. nginx

`/etc/nginx/sites-available/gastos`:

```nginx
server {
    listen 80;
    server_name gastos.example.com;

    location /static/ {
        alias /home/<usuario>/webapps/gastos/staticfiles/;
        expires 7d;
    }

    location / {
        include proxy_params;
        proxy_pass http://unix:/run/gastos.sock;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/gastos /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Si el servidor tiene otras apps, no borres el sitio `default` de nginx: cada app se elige por su
`server_name`.

### 5. HTTPS

El login necesita HTTPS (las cookies son seguras cuando `DEBUG=False`).

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d gastos.example.com      # elegir redirigir HTTP a HTTPS
```

Para probar antes de tener HTTPS, agregar temporalmente `SECURE_COOKIES=False` al `.env` y
reiniciar con `sudo systemctl restart gastos`. Quitarlo después.

### 6. Copias de seguridad

Con `crontab -e`, una copia diaria de la base:

```
0 3 * * * mkdir -p ~/backups && sqlite3 ~/webapps/gastos/db.sqlite3 ".backup ~/backups/gastos-$(date +\%F).sqlite3"
```

### Actualizar

```bash
cd ~/webapps/gastos
git pull
uv sync --no-dev
uv run manage.py migrate
uv run manage.py collectstatic --noinput
sudo systemctl restart gastos
```

Los cambios en `.env` se aplican con `sudo systemctl restart gastos`.

### Problemas comunes

- **La página se ve sin estilos** (los íconos aparecen como texto: `add`, `chevron_left`):
  faltan los estáticos. Revisá que `.env` no tenga `STATIC_ROOT`, corré `collectstatic` y
  verificá que exista `staticfiles/vendor/beercss/`.
- **502 Bad Gateway:** gunicorn no está corriendo; ver `sudo journalctl -u gastos -n 50`.
- **400 Bad Request:** el dominio no está en `ALLOWED_HOSTS`.
- **"CSRF verification failed" al ingresar:** revisar `CSRF_TRUSTED_ORIGINS` (debe empezar con
  `https://`).
- **No se puede iniciar sesión por HTTP:** es esperado con `DEBUG=False`; configurar HTTPS.

## Desarrollo

- Tests: `uv run pytest`
- Lint/formato: `uv run ruff check . && uv run ruff format .`
- Agregar dependencias: `uv add <paquete>` (o `uv add --dev <paquete>`)
- Base de datos: SQLite por defecto; definir `DATABASE_URL` para usar Postgres.
- Librerías de interfaz incluidas en el repo (sin CDN ni build): BeerCSS 5.0.3 (Material
  Design 3) y htmx 2.0.11, en `static/vendor/`.
