from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import AnswerOption, Attempt, Category, Question, Quiz


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("test_admin", password="test-password")
        self.reader = User.objects.create_user("reader", password="test-password")
        self.category = Category.objects.create(name="Наука", slug="science")
        self.quiz = Quiz.objects.create(
            author=self.admin, category=self.category,
            title="Викторина", description="Описание", is_published=True,
        )
        self.question = Question.objects.create(quiz=self.quiz, text="Первый вопрос")
        AnswerOption.objects.create(question=self.question, text="Да", is_correct=True)
        AnswerOption.objects.create(question=self.question, text="Нет")
        self.client.force_login(self.admin)

    def question_data(self):
        return {
            "quiz": self.quiz.pk, "text": "Второй вопрос", "position": "2",
            "options-TOTAL_FORMS": "2", "options-INITIAL_FORMS": "0",
            "options-MIN_NUM_FORMS": "2", "options-MAX_NUM_FORMS": "6",
            "options-0-position": "1", "options-0-text": "Первый",
            "options-0-is_correct": "on",
            "options-1-position": "2", "options-1-text": "Второй",
            "_save": "Сохранить",
        }

    def test_non_staff_cannot_enter_admin(self):
        self.client.force_login(self.reader)
        for name in ["admin:index", "admin:quizzes_attempt_changelist"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith(reverse("admin:login")))

    def test_admin_home_is_available(self):
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("admin:quizzes_question_changelist"))

    def test_admin_can_publish_valid_quiz(self):
        response = self.client.post(reverse("admin:quizzes_quiz_change", args=[self.quiz.pk]), {
            "title": self.quiz.title, "description": self.quiz.description,
            "category": self.category.pk, "author": self.admin.pk,
            "is_published": "on", "_save": "Сохранить",
        })
        self.assertRedirects(response, reverse("admin:quizzes_quiz_changelist"))
        self.quiz.refresh_from_db()
        self.assertTrue(self.quiz.is_published)

    def test_admin_cannot_publish_empty_quiz(self):
        empty = Quiz.objects.create(
            author=self.admin, category=self.category, title="Пустая", description="Описание",
        )
        response = self.client.post(reverse("admin:quizzes_quiz_change", args=[empty.pk]), {
            "title": empty.title, "description": empty.description,
            "category": self.category.pk, "author": self.admin.pk,
            "is_published": "on", "_save": "Сохранить",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("is_published", response.context["adminform"].form.errors)
        empty.refresh_from_db()
        self.assertFalse(empty.is_published)

    def test_question_and_answers_save_on_one_page(self):
        response = self.client.post(reverse("admin:quizzes_question_add"), self.question_data())
        self.assertRedirects(response, reverse("admin:quizzes_question_changelist"))
        question = self.quiz.questions.get(text="Второй вопрос")
        self.assertEqual(question.options.count(), 2)
        self.assertEqual(question.options.filter(is_correct=True).count(), 1)
        self.quiz.refresh_from_db()
        self.assertFalse(self.quiz.is_published)

    def test_multiple_correct_answers_are_rejected(self):
        data = self.question_data()
        data["options-1-is_correct"] = "on"
        response = self.client.post(reverse("admin:quizzes_question_add"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.quiz.questions.count(), 1)
        self.quiz.refresh_from_db()
        self.assertTrue(self.quiz.is_published)

    def test_admin_question_deletion_unpublishes_quiz(self):
        response = self.client.post(
            reverse("admin:quizzes_question_delete", args=[self.question.pk]), {"post": "yes"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Question.objects.filter(pk=self.question.pk).exists())
        self.quiz.refresh_from_db()
        self.assertFalse(self.quiz.is_published)

    def test_results_are_read_only(self):
        attempt = Attempt.objects.create(
            user=self.reader, quiz=self.quiz, quiz_title=self.quiz.title,
            score=1, total_questions=1,
        )
        url = reverse("admin:quizzes_attempt_change", args=[attempt.pk])
        self.assertContains(self.client.get(url), "100%")
        self.assertEqual(self.client.post(url, {"score": "0", "_save": "Сохранить"}).status_code, 403)
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 1)
