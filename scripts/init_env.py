"""Создать локальный .env со случайными секретами, не перезаписывая существующий."""
import secrets
from pathlib import Path

base = Path(__file__).resolve().parent.parent
target = base / ".env"
if target.exists():
    print(".env уже существует; настройки сохранены.")
else:
    template = (base / ".env.example").read_text(encoding="utf-8")
    template = template.replace("DJANGO_SECRET_KEY=\n", f"DJANGO_SECRET_KEY={secrets.token_urlsafe(64)}\n")
    template = template.replace("POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={secrets.token_urlsafe(32)}\n")
    target.write_text(template, encoding="utf-8")
    print("Создан .env со случайными ключом приложения и паролем базы данных.")
