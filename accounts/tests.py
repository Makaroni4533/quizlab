from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AccountTests(TestCase):
    def test_signup_creates_user_and_logs_them_in(self):
        response = self.client.post(reverse("accounts:signup"), {
            "username": "new_user", "password1": "not-common-password-2026",
            "password2": "not-common-password-2026",
        })
        user = get_user_model().objects.get(username="new_user")
        self.assertTrue(user.check_password("not-common-password-2026"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertRedirects(response, reverse("quizzes:dashboard"))

    def test_signup_rejects_weak_password(self):
        response = self.client.post(reverse("accounts:signup"), {
            "username": "new_user", "password1": "123", "password2": "123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(get_user_model().objects.exists())

    def test_login_and_post_logout(self):
        get_user_model().objects.create_user(username="reader", password="a-password-2026")
        response = self.client.post(reverse("accounts:login"), {"username": "reader", "password": "a-password-2026"})
        self.assertRedirects(response, reverse("quizzes:dashboard"))
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), reverse("quizzes:catalog"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_does_not_redirect_to_external_next_url(self):
        get_user_model().objects.create_user(username="reader", password="a-password-2026")
        response = self.client.post(reverse("accounts:login"), {
            "username": "reader", "password": "a-password-2026", "next": "https://example.com/",
        })
        self.assertEqual(response.url, reverse("quizzes:dashboard"))
