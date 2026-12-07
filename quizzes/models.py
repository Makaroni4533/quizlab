from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Category(models.Model):
    name = models.CharField("название", max_length=100, unique=True)
    slug = models.SlugField("адрес", unique=True, max_length=100)

    class Meta:
        ordering = ["name"]
        verbose_name = "категория"
        verbose_name_plural = "категории"

    def __str__(self):
        return self.name


class Quiz(models.Model):
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quizzes",
        verbose_name="автор",
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="quizzes", verbose_name="категория"
    )
    title = models.CharField("название", max_length=160)
    description = models.TextField("описание", max_length=2000)
    is_published = models.BooleanField("опубликована", default=False)
    created_at = models.DateTimeField("создана", auto_now_add=True)
    updated_at = models.DateTimeField("изменена", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "викторина"
        verbose_name_plural = "викторины"

    def __str__(self):
        return self.title

    def publication_errors(self):
        errors = []
        if not self.title.strip() or not self.description.strip():
            errors.append("Заполните название и описание викторины.")
        questions = list(self.questions.prefetch_related("options"))
        if not questions:
            errors.append("Добавьте хотя бы один вопрос.")
        for index, question in enumerate(questions, 1):
            options = list(question.options.all())
            if not question.text.strip():
                errors.append(f"Вопрос {index}: заполните текст.")
            if not 2 <= len(options) <= 6:
                errors.append(f"Вопрос {index}: нужно от 2 до 6 вариантов ответа.")
            if any(not option.text.strip() for option in options):
                errors.append(f"Вопрос {index}: заполните все варианты ответа.")
            if sum(option.is_correct for option in options) != 1:
                errors.append(f"Вопрос {index}: отметьте ровно один правильный ответ.")
        return errors


class Question(models.Model):
    quiz = models.ForeignKey(
        Quiz, on_delete=models.CASCADE, related_name="questions", verbose_name="викторина"
    )
    text = models.CharField("текст вопроса", max_length=1000)
    position = models.PositiveIntegerField("порядок", default=1)

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "вопрос"
        verbose_name_plural = "вопросы"

    def __str__(self):
        return self.text[:100]


class AnswerOption(models.Model):
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="options", verbose_name="вопрос"
    )
    text = models.CharField("вариант ответа", max_length=500)
    is_correct = models.BooleanField("правильный ответ", default=False)
    position = models.PositiveIntegerField("порядок", default=1)

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "вариант ответа"
        verbose_name_plural = "варианты ответа"

    def __str__(self):
        return self.text[:100]


class Attempt(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attempts",
        verbose_name="пользователь",
    )
    quiz = models.ForeignKey(
        Quiz, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="attempts", verbose_name="викторина",
    )
    quiz_title = models.CharField("название при прохождении", max_length=160)
    score = models.PositiveIntegerField("правильных ответов")
    total_questions = models.PositiveIntegerField("всего вопросов")
    completed_at = models.DateTimeField("завершено", auto_now_add=True)

    class Meta:
        ordering = ["-completed_at", "-pk"]
        verbose_name = "прохождение"
        verbose_name_plural = "прохождения"
        constraints = [
            models.CheckConstraint(condition=Q(total_questions__gte=1), name="attempt_has_questions"),
            models.CheckConstraint(condition=Q(score__lte=F("total_questions")), name="attempt_valid_score"),
        ]

    @property
    def percentage(self):
        return round(self.score / self.total_questions * 100)

    def __str__(self):
        return f"{self.user} — {self.quiz_title}: {self.score}/{self.total_questions}"
