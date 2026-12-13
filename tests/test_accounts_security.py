import os
import subprocess
import sys
from pathlib import Path

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from accounts.models import UserProfile
from analytics.models import Cohort
from tests.helpers import NO_AI, PGTestCase, login, make_user

BASE = Path(__file__).resolve().parent.parent
SIGNUP = {"certificate_name": "Talha Ahmed", "username": "talha1", "password1": "Zx9!kqLmPw44", "password2": "Zx9!kqLmPw44",
          "persona": "student", "industry": "", "cohort_code": "", "agree_terms": "on"}


@NO_AI
class Signup(PGTestCase):
    def test_signup_creates_user_profile_and_consent_record(self):
        r = Client().post("/accounts/signup/", SIGNUP)
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)
        u = User.objects.get(username="talha1")
        self.assertEqual(u.first_name, "Talha Ahmed")
        self.assertIsNotNone(u.profile.consented_at)
        self.assertFalse(u.profile.research_opt_in)   # opt-in is never pre-ticked
        self.assertEqual(u.profile.persona, "student")

    def test_privacy_notice_must_be_accepted(self):
        data = {k: v for k, v in SIGNUP.items() if k != "agree_terms"}
        r = Client().post("/accounts/signup/", data)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="talha1").exists())

    def test_username_is_case_insensitively_unique(self):
        make_user("Talha1")
        r = Client().post("/accounts/signup/", SIGNUP)
        self.assertContains(r, "already taken")

    def test_weak_password_rejected(self):
        r = Client().post("/accounts/signup/", dict(SIGNUP, password1="12345678", password2="12345678"))
        self.assertFalse(User.objects.filter(username="talha1").exists())

    def test_cohort_code_is_validated_and_joined(self):
        owner = make_user("teacher")
        cohort = Cohort.objects.create(name="Class A", owner=owner)
        bad = Client().post("/accounts/signup/", dict(SIGNUP, cohort_code="ZZZZZZ"))
        self.assertContains(bad, "could not find that code")
        Client().post("/accounts/signup/", dict(SIGNUP, cohort_code=cohort.code.lower()))
        self.assertEqual(User.objects.get(username="talha1").profile.cohort, cohort)

    def test_research_opt_in_can_be_chosen(self):
        Client().post("/accounts/signup/", dict(SIGNUP, research_opt_in="on"))
        self.assertTrue(User.objects.get(username="talha1").profile.research_opt_in)

    def test_pages_render(self):
        c = Client()
        for url in ("/accounts/signup/", "/accounts/login/", "/accounts/privacy/", "/accounts/guide/", "/knowledge/", "/healthz/", "/robots.txt"):
            self.assertEqual(c.get(url).status_code, 200, url)

    def test_username_check_endpoint(self):
        make_user("taken")
        c = Client()
        self.assertTrue(c.get("/accounts/check-username/?username=fresh1").json()["available"])
        d = c.get("/accounts/check-username/?username=taken").json()
        self.assertFalse(d["available"])
        self.assertTrue(d["suggestions"])
        self.assertFalse(c.get("/accounts/check-username/?username=bad name!").json()["valid"])

    def test_username_check_is_rate_limited(self):
        c = Client()
        codes = [c.get("/accounts/check-username/?username=abc").status_code for _ in range(45)]
        self.assertIn(429, codes)


@NO_AI
class LoginThrottle(PGTestCase):
    def test_five_failures_lock_the_account_for_that_client(self):
        make_user("victim")
        c = Client()
        for _ in range(5):
            c.post("/accounts/login/", {"username": "victim", "password": "wrong"})
        r = c.post("/accounts/login/", {"username": "victim", "password": "Str0ng-pass-123"})
        self.assertEqual(r.status_code, 429)
        self.assertContains(r, "Too many failed attempts", status_code=429)

    def test_good_login_works_and_clears_counter(self):
        make_user("ok")
        c = Client()
        for _ in range(3):
            c.post("/accounts/login/", {"username": "ok", "password": "wrong"})
        r = c.post("/accounts/login/", {"username": "ok", "password": "Str0ng-pass-123"})
        self.assertEqual(r.status_code, 302)

    def test_logout_requires_post(self):
        u = make_user("lo")
        c = Client()
        login(c, u)
        self.assertEqual(c.get("/accounts/logout/").status_code, 405)
        self.assertEqual(c.post("/accounts/logout/").status_code, 302)


@NO_AI
class SettingsPage(PGTestCase):
    def setUp(self):
        super().setUp()
        self.u = make_user("setty")
        self.c = Client()
        login(self.c, self.u)

    def test_update_profile_and_leave_research(self):
        self.u.profile.research_opt_in = True
        self.u.profile.save()
        r = self.c.post("/accounts/settings/", {"update_profile": "1", "display_name": "New  Name", "persona": "it"})
        self.assertRedirects(r, "/accounts/settings/")
        self.u.refresh_from_db()
        self.u.profile.refresh_from_db()
        self.assertEqual(self.u.first_name, "New Name")
        self.assertFalse(self.u.profile.research_opt_in)
        self.assertFalse(self.u.profile.show_on_leaderboard)
        self.assertEqual(self.u.profile.persona, "it")

    def test_invalid_class_code_rejected(self):
        r = self.c.post("/accounts/settings/", {"update_profile": "1", "display_name": "A B", "persona": "it", "cohort_code": "NOPE12"})
        self.assertContains(r, "could not find")

    def test_oversized_avatar_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        big = SimpleUploadedFile("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024 + 10), content_type="image/png")
        r = self.c.post("/accounts/settings/", {"update_profile": "1", "display_name": "A B", "persona": "it", "avatar": big})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(UserProfile.objects.get(user=self.u).avatar)

    def test_password_change_keeps_user_logged_in(self):
        r = self.c.post("/accounts/settings/", {"change_password": "1", "old_password": "Str0ng-pass-123",
                                                "new_password1": "An0ther-Pass-987", "new_password2": "An0ther-Pass-987"})
        self.assertRedirects(r, "/accounts/settings/")
        self.assertEqual(self.c.get("/dashboard/").status_code, 200)

    def test_delete_account_needs_password_and_removes_everything(self):
        sc = self.start(self.u, "EMAIL")
        self.post_answer(self.c, sc, "phishing")
        bad = self.c.post("/accounts/settings/", {"delete_account": "1", "password": "nope"})
        self.assertTrue(User.objects.filter(username="setty").exists())
        r = self.c.post("/accounts/settings/", {"delete_account": "1", "password": "Str0ng-pass-123"})
        self.assertFalse(User.objects.filter(username="setty").exists())
        from submissions.models import Submission
        self.assertEqual(Submission.objects.count(), 0)


class SecurityConfig(TestCase):
    def run_settings(self, env):
        # explicit empty values stop a developer's own .env file from leaking into these checks
        full = {**os.environ, "DJANGO_SECRET_KEY": "", "DEBUG": ""}
        full.update(env)
        return subprocess.run([sys.executable, "-c", "import django, os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; "
                               "from django.conf import settings; print(settings.DEBUG, bool(settings.SECRET_KEY))"],
                              cwd=BASE, env=full, capture_output=True, text=True)

    def test_production_refuses_to_start_without_a_secret_key(self):
        r = self.run_settings({"DEBUG": "False"})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", r.stderr)

    def test_debug_defaults_to_off(self):
        r = self.run_settings({"DJANGO_SECRET_KEY": "x" * 50})
        self.assertEqual(r.stdout.split()[0], "False")

    def test_deploy_checklist_has_no_warnings_when_hardened(self):
        env = {"DJANGO_SECRET_KEY": "Zq8!vN3#xT6@mR1$pL9&wB4^cF7*hJ2%yD5(gK0)aS" * 2, "SECURE_HSTS_PRELOAD": "1", "DEBUG": "False", "SECURE_SSL_REDIRECT": "1", "SECURE_HSTS_SECONDS": "3600",
               "BEHIND_PROXY": "1", "ALLOWED_HOSTS": "example.com"}
        full = {**os.environ, **env}
        r = subprocess.run([sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"], cwd=BASE, env=full, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_empty_database_url_from_env_example_means_sqlite(self):
        r = subprocess.run([sys.executable, "-c", "import os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; "
                            "from django.conf import settings; print(settings.DATABASES['default']['ENGINE'])"],
                           cwd=BASE, env={**os.environ, "DATABASE_URL": "", "DEBUG": "True"}, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "django.db.backends.sqlite3", r.stderr)

    def test_a_copied_env_example_boots(self):
        import tempfile, shutil
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(BASE, d + "/p", ignore=shutil.ignore_patterns("venv", "audio", "staticfiles", "*.sqlite3", "__pycache__", ".git"))
            shutil.copy(d + "/p/.env.example", d + "/p/.env")
            env = {k: v for k, v in os.environ.items() if k not in ("DJANGO_SECRET_KEY", "DEBUG", "DATABASE_URL", "GEMINI_API_KEY")}
            with open(d + "/p/.env", "a") as f:
                f.write("\nDEBUG=True\nDJANGO_SECRET_KEY=copied-env-test\n")
            r = subprocess.run([sys.executable, "manage.py", "check"], cwd=d + "/p", env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_debug_off_without_collectstatic_still_serves_pages_and_css(self):
        """Regression: DEBUG=False + no `collectstatic` used to crash with 'Missing staticfiles manifest entry'."""
        import shutil, tempfile
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(BASE, d + "/p", ignore=shutil.ignore_patterns("venv", "audio", "staticfiles", "*.sqlite3", "__pycache__", ".git", ".env"))
            code = ("import os, django; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup();"
                    "from django.test import Client; c=Client();"
                    "print(c.get('/').status_code, c.get('/static/css/main.css').status_code, c.get('/accounts/login/').status_code)")
            env = {**os.environ, "DEBUG": "False", "DJANGO_SECRET_KEY": "regression-key", "ALLOWED_HOSTS": "testserver", "DATABASE_URL": ""}
            r = subprocess.run([sys.executable, "-c", code], cwd=d + "/p", env=env, capture_output=True, text=True)
            self.assertEqual(r.stdout.strip().split()[-3:], ["200", "200", "200"], r.stdout + r.stderr)

    def test_error_pages(self):
        r = Client().get("/definitely-not-a-page/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "could not find", status_code=404)

    def test_security_headers_present(self):
        r = Client().get("/accounts/login/")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertEqual(r["X-Frame-Options"], "DENY")
