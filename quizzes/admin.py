from django import forms
from django.contrib import admin
from django.db import models
from django.forms.models import BaseInlineFormSet

from .models import AnswerOption, Attempt, Category, Question, Quiz


class QuizAdminForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = "__all__"
        labels = {"is_published": "Показывать на сайте"}
        help_texts = {
            "is_published": "Сначала сохраните викторину и добавьте вопросы. Затем включите публикацию.",
        }

    def clean(self):
        data = super().clean()
        if data.get("is_published"):
            if not self.instance.pk:
                self.add_error("is_published", "Сначала сохраните викторину и добавьте вопросы.")
            else:
                for error in self.instance.publication_errors():
                    self.add_error("is_published", error)
        return data


class AnswerInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        answers = []
        for form in self.forms:
            data = form.cleaned_data
            if data.get("text") and not data.get("DELETE"):
                answers.append(data)
        if not 2 <= len(answers) <= 6:
            raise forms.ValidationError("Нужно от 2 до 6 вариантов ответа.")
        if sum(answer.get("is_correct", False) for answer in answers) != 1:
            raise forms.ValidationError("Отметьте один правильный ответ.")
        texts = [answer["text"].casefold() for answer in answers]
        if len(set(texts)) != len(texts):
            raise forms.ValidationError("Варианты ответа не должны повторяться.")


class AnswerInline(admin.TabularInline):
    model = AnswerOption
    formset = AnswerInlineFormSet
    fields = ["position", "text", "is_correct"]
    extra = 0
    min_num = 2
    max_num = 6


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    form = QuizAdminForm
    fields = ["title", "description", "category", "author", "is_published"]
    list_display = ["title", "category", "author", "is_published"]
    search_fields = ["title"]
    search_help_text = "Поиск по названию викторины."
    actions = None
    list_per_page = 20

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        initial["author"] = request.user.pk
        return initial


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    fields = ["quiz", "text", "position"]
    list_display = ["text", "quiz", "position"]
    search_fields = ["text", "quiz__title"]
    search_help_text = "Поиск по тексту вопроса или названию викторины."
    ordering = ["quiz__title", "position", "pk"]
    formfield_overrides = {
        models.CharField: {"widget": forms.Textarea(attrs={"rows": 3, "cols": 65})},
    }
    inlines = [AnswerInline]
    actions = None
    list_per_page = 20

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        obj.quiz.is_published = False
        obj.quiz.save()

    def delete_model(self, request, obj):
        quiz = obj.quiz
        super().delete_model(request, obj)
        quiz.is_published = False
        quiz.save()


class CategoryAdminForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug"]
        labels = {"slug": "Короткое название"}
        help_texts = {"slug": "Заполняется автоматически по названию категории."}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    form = CategoryAdminForm
    list_display = ["name"]
    prepopulated_fields = {"slug": ["name"]}
    search_fields = ["name"]
    search_help_text = "Поиск по названию категории."
    actions = None


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ["user", "quiz_name", "answers_count", "percent", "completed_at"]
    fields = ["user", "quiz_name", "answers_count", "percent", "completed_at"]
    readonly_fields = fields
    search_fields = ["user__username", "quiz_title"]
    search_help_text = "Поиск по имени пользователя или названию викторины."
    actions = None
    list_per_page = 20

    @admin.display(description="Викторина")
    def quiz_name(self, obj):
        return obj.quiz_title

    @admin.display(description="Верных ответов")
    def answers_count(self, obj):
        return f"{obj.score} из {obj.total_questions}"

    @admin.display(description="Процент")
    def percent(self, obj):
        return f"{obj.percentage}%"

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["title"] = "Результаты прохождения"
        return super().changelist_view(request, extra_context=extra_context)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
