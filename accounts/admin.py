from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User


admin.site.unregister(User)


@admin.register(User)
class SimpleUserAdmin(UserAdmin):
    list_display = ["username", "email", "is_active", "is_staff"]
    list_filter = []
    search_fields = ["username", "email"]
    search_help_text = "Поиск по имени пользователя или электронной почте."
    actions = None
    fieldsets = [
        ("Логин и пароль", {"fields": ["username", "password"]}),
        ("Личные данные", {"fields": ["first_name", "last_name", "email"]}),
        ("Доступ", {"fields": ["is_active", "is_staff"]}),
        ("Дополнительные права", {
            "fields": ["is_superuser", "groups", "user_permissions"],
            "classes": ["collapse"],
        }),
    ]
