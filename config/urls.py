from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("accounts/", include("accounts.urls")),
    path("", include("quizzes.urls")),
]
admin.site.site_header = "Админка сайта викторин"
admin.site.site_title = "Админка"
admin.site.index_title = "Разделы админки"
admin.site.enable_nav_sidebar = False
