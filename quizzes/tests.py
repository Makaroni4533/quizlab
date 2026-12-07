from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import AnswerOption, Attempt, Category, Question, Quiz


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class QuizTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user("author", password="test-password")
        self.reader = User.objects.create_user("reader", password="test-password")
        self.category = Category.objects.create(name="Программирование", slug="code")
        self.quiz = Quiz.objects.create(
            author=self.author, category=self.category,
            title="Основы Python", description="Простые вопросы", is_published=True,
        )
        self.question = Question.objects.create(quiz=self.quiz, text="Язык проекта?")
        self.correct = AnswerOption.objects.create(
            question=self.question, text="Python", is_correct=True,
        )
        self.wrong = AnswerOption.objects.create(question=self.question, text="Java")

    def question_data(self):
        return {
            "text": "Новый вопрос", "position": "2",
            "answer_1": "Первый ответ", "answer_2": "Второй ответ", "correct_answer": "1",
        }

    def test_catalog_search_and_drafts(self):
        url = reverse("quizzes:catalog")
        self.assertContains(self.client.get(url), self.quiz.title)
        self.assertNotContains(self.client.get(url, {"search": "нет такого"}), self.quiz.title)
        self.assertContains(self.client.get(url, {"category": self.category.pk}), self.quiz.title)
        self.assertEqual(self.client.get(url, {"category": "wrong"}).status_code, 200)
        self.quiz.is_published = False
        self.quiz.save()
        self.assertNotContains(self.client.get(url), self.quiz.title)
        self.assertEqual(self.client.get(reverse("quizzes:detail", args=[self.quiz.pk])).status_code, 404)

    def test_guest_must_log_in(self):
        response = self.client.get(reverse("quizzes:create"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("accounts:login")))

    def test_other_user_cannot_change_quiz_or_questions(self):
        self.client.force_login(self.reader)
        for name, args in [
            ("edit", [self.quiz.pk]), ("delete", [self.quiz.pk]),
            ("publish", [self.quiz.pk]), ("question_add", [self.quiz.pk]),
            ("question_edit", [self.quiz.pk, self.question.pk]),
            ("question_delete", [self.quiz.pk, self.question.pk]),
        ]:
            with self.subTest(page=name):
                response = self.client.post(reverse("quizzes:" + name, args=args))
                self.assertEqual(response.status_code, 403)

    def test_create_edit_and_delete_quiz(self):
        self.client.force_login(self.author)
        data = {"title": "Новая", "description": "Описание", "category": self.category.pk}
        self.client.post(reverse("quizzes:create"), data)
        quiz = Quiz.objects.get(title="Новая")
        self.assertEqual(quiz.author, self.author)
        self.assertFalse(quiz.is_published)

        data["title"] = "Изменено"
        self.client.post(reverse("quizzes:edit", args=[quiz.pk]), data)
        quiz.refresh_from_db()
        self.assertEqual(quiz.title, "Изменено")

        url = reverse("quizzes:delete", args=[quiz.pk])
        self.client.get(url)
        self.assertTrue(Quiz.objects.filter(pk=quiz.pk).exists())
        self.client.post(url)
        self.assertFalse(Quiz.objects.filter(pk=quiz.pk).exists())

    def test_quiz_requires_title(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse("quizzes:create"), {
            "title": "", "description": "Описание", "category": self.category.pk,
        })
        self.assertIn("title", response.context["form"].errors)
        self.assertEqual(Quiz.objects.count(), 1)

    def test_add_and_edit_question(self):
        self.client.force_login(self.author)
        data = self.question_data()
        self.client.post(reverse("quizzes:question_add", args=[self.quiz.pk]), data)
        question = self.quiz.questions.get(text="Новый вопрос")
        self.assertEqual(question.options.count(), 2)
        self.assertEqual(question.options.filter(is_correct=True).get().text, "Первый ответ")
        self.quiz.refresh_from_db()
        self.assertFalse(self.quiz.is_published)

        data["answer_1"] = "Изменённый вариант"
        data["correct_answer"] = "2"
        self.client.post(reverse("quizzes:question_edit", args=[self.quiz.pk, question.pk]), data)
        self.assertEqual(question.options.count(), 2)
        self.assertEqual(question.options.filter(is_correct=True).get().text, "Второй ответ")

    def test_question_validation(self):
        self.client.force_login(self.author)
        for changes, field in [
            ({"answer_2": ""}, "answer_2"),
            ({"correct_answer": "6"}, "correct_answer"),
            ({"answer_2": "ПЕРВЫЙ ОТВЕТ"}, "answer_2"),
            ({"position": "0"}, "position"),
        ]:
            with self.subTest(changes=changes):
                data = self.question_data()
                data.update(changes)
                response = self.client.post(reverse("quizzes:question_add", args=[self.quiz.pk]), data)
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(self.quiz.questions.count(), 1)

    def test_question_cannot_be_accessed_through_another_quiz(self):
        self.client.force_login(self.author)
        other = Quiz.objects.create(
            author=self.author, category=self.category, title="Другая", description="Описание",
        )
        url = reverse("quizzes:question_edit", args=[other.pk, self.question.pk])
        self.assertEqual(self.client.post(url, self.question_data()).status_code, 404)

    def test_publication_requires_questions_and_correct_answer(self):
        self.client.force_login(self.author)
        empty = Quiz.objects.create(
            author=self.author, category=self.category, title="Пустая", description="Описание",
        )
        self.client.post(reverse("quizzes:publish", args=[empty.pk]))
        empty.refresh_from_db()
        self.assertFalse(empty.is_published)

        self.correct.is_correct = False
        self.correct.save()
        self.quiz.is_published = False
        self.quiz.save()
        self.client.post(reverse("quizzes:publish", args=[self.quiz.pk]))
        self.quiz.refresh_from_db()
        self.assertFalse(self.quiz.is_published)

        self.correct.is_correct = True
        self.correct.save()
        self.client.post(reverse("quizzes:publish", args=[self.quiz.pk]))
        self.quiz.refresh_from_db()
        self.assertTrue(self.quiz.is_published)

    def test_correct_answer_saves_result(self):
        self.client.force_login(self.reader)
        response = self.client.post(reverse("quizzes:take", args=[self.quiz.pk]), {
            f"question_{self.question.pk}": str(self.correct.pk),
        })
        attempt = Attempt.objects.get()
        self.assertEqual(attempt.user, self.reader)
        self.assertEqual((attempt.score, attempt.total_questions, attempt.percentage), (1, 1, 100))
        self.assertRedirects(response, reverse("quizzes:result", args=[attempt.pk]))

    def test_server_ignores_forged_score(self):
        self.client.force_login(self.reader)
        self.client.post(reverse("quizzes:take", args=[self.quiz.pk]), {
            f"question_{self.question.pk}": str(self.wrong.pk), "score": "100",
        })
        self.assertEqual(Attempt.objects.get().score, 0)

    def test_missing_or_foreign_answer_does_not_save_result(self):
        self.client.force_login(self.reader)
        other_question = Question.objects.create(quiz=self.quiz, text="Другой вопрос")
        foreign = AnswerOption.objects.create(question=other_question, text="Да", is_correct=True)
        AnswerOption.objects.create(question=other_question, text="Нет")
        for value in ["", str(foreign.pk), "not-a-number"]:
            data = {
                f"question_{self.question.pk}": value,
                f"question_{other_question.pk}": str(foreign.pk),
            }
            response = self.client.post(reverse("quizzes:take", args=[self.quiz.pk]), data)
            self.assertTrue(response.context["form"].errors)
            self.assertFalse(Attempt.objects.exists())

    def test_draft_cannot_be_taken(self):
        self.client.force_login(self.reader)
        self.quiz.is_published = False
        self.quiz.save()
        url = reverse("quizzes:take", args=[self.quiz.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_history_is_private_and_survives_quiz_deletion(self):
        attempt = Attempt.objects.create(
            user=self.reader, quiz=self.quiz, quiz_title=self.quiz.title, score=1, total_questions=1,
        )
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse("quizzes:result", args=[attempt.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("quizzes:dashboard")).context["attempts"].count(), 0)
        self.client.post(reverse("quizzes:delete", args=[self.quiz.pk]))
        attempt.refresh_from_db()
        self.assertIsNone(attempt.quiz_id)
        self.assertEqual(attempt.quiz_title, "Основы Python")
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(reverse("quizzes:result", args=[attempt.pk])), "100%")

    def test_csrf_protects_deletion(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        response = client.post(reverse("quizzes:delete", args=[self.quiz.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Quiz.objects.filter(pk=self.quiz.pk).exists())

    @override_settings(DEBUG=False)
    def test_error_pages(self):
        self.assertContains(self.client.get("/missing/"), "Ошибка 404", status_code=404)
        client = Client(raise_request_exception=False)
        with patch("quizzes.views.Quiz.objects.filter", side_effect=RuntimeError("test")):
            self.assertContains(client.get(reverse("quizzes:catalog")), "Ошибка 500", status_code=500)

    def test_demo_data_can_be_added_twice(self):
        output = StringIO()
        call_command("seed_demo", stdout=output)
        count = Quiz.objects.count()
        call_command("seed_demo", stdout=output)
        self.assertEqual(Quiz.objects.count(), count)
