from django.urls import path
from . import views

app_name = "quizzes"
urlpatterns = [
    path("", views.catalog, name="catalog"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("quizzes/create/", views.create, name="create"),
    path("quizzes/<int:pk>/", views.detail, name="detail"),
    path("quizzes/<int:pk>/edit/", views.edit, name="edit"),
    path("quizzes/<int:pk>/delete/", views.delete, name="delete"),
    path("quizzes/<int:pk>/publish/", views.publish, name="publish"),
    path("quizzes/<int:pk>/unpublish/", views.unpublish, name="unpublish"),
    path("quizzes/<int:pk>/questions/add/", views.question_edit, name="question_add"),
    path("quizzes/<int:pk>/questions/<int:question_pk>/edit/", views.question_edit, name="question_edit"),
    path("quizzes/<int:pk>/questions/<int:question_pk>/delete/", views.question_delete, name="question_delete"),
    path("quizzes/<int:pk>/take/", views.take, name="take"),
    path("results/<int:pk>/", views.result, name="result"),
]
