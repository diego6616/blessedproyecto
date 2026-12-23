# Blessed Barbershop

Sistema web de reservas para una barbería, hecho con Django y MySQL. Tiene paneles para administrador, barbero y cliente, gestión de servicios y disponibilidad, códigos QR por reserva y gráficos.

## Cómo ejecutarlo

Requiere Python 3.10 a 3.12 y una base MySQL vacía llamada `blessed`.

```powershell
pip install -r requirements.txt
cd blessedBarbershop
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(50))"
$env:DJANGO_DEBUG = "1"
$env:ADMIN_PASSWORD = "elige-una-contraseña"
python manage.py migrate
python manage.py runserver
```

La primera migración crea el usuario `admin` con la contraseña de `ADMIN_PASSWORD`. Si MySQL no usa `root` sin contraseña, define también `DB_USER` y `DB_PASSWORD`.
