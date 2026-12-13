from unittest import mock

from django.core.cache import cache
from django.test import Client, override_settings

from ai_engine.scenario_types import SCENARIO_TYPES
from scenarios.models import Scenario, ScenarioTemplate
from submissions.models import Submission, UserCategoryStats
from tests.helpers import NO_AI, PGTestCase, login, make_user


@NO_AI
class Gameplay(PGTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user("alice")
        self.c = Client()
        login(self.c, self.user)

    def test_dashboard_loads_for_new_user(self):
        r = self.c.get("/dashboard/")
        self.assertContains(r, "Incidents")
        self.assertContains(r, "Daily mission")

    def test_root_redirects_signed_in_user_to_dashboard_and_shows_landing_to_visitors(self):
        self.assertRedirects(self.c.get("/"), "/dashboard/")
        self.assertContains(Client().get("/"), "Spot the scam before you click")

    def test_start_requires_post_and_get_creates_nothing(self):
        r = self.c.get("/start/EMAIL/")
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)
        self.assertEqual(Scenario.objects.count(), 0)

    def test_start_post_creates_scenario_with_provenance(self):
        r = self.c.post("/start/EMAIL/")
        sc = Scenario.objects.get()
        self.assertRedirects(r, f"/attempt/{sc.id}/", fetch_redirect_response=False)
        self.assertEqual(sc.generation_source, "demo")
        self.assertEqual(sc.model_name, "offline-bank")
        self.assertTrue(sc.content_hash)

    def test_start_cooldown_blocks_rapid_repeats(self):
        self.c.post("/start/EMAIL/")
        self.c.post("/start/VOICE/")
        self.assertEqual(Scenario.objects.count(), 1)

    @override_settings(PG_DAILY_INCIDENT_CAP=2, PG_START_COOLDOWN_SECONDS=0)
    def test_daily_cap(self):
        for _ in range(4):
            self.c.post("/start/EMAIL/")
            cache.clear()
        self.assertEqual(Scenario.objects.count(), 2)

    def test_unknown_type_is_harmless(self):
        self.assertEqual(self.c.post("/start/NOPE/").status_code, 302)
        self.assertEqual(Scenario.objects.count(), 0)

    def test_every_attack_type_page_renders_with_a_decision_panel(self):
        for key in SCENARIO_TYPES:
            sc = self.start(self.user, key)
            r = self.c.get(f"/attempt/{sc.id}/")
            self.assertEqual(r.status_code, 200, key)
            self.assertContains(r, 'name="verdict"')
            self.assertContains(r, "Your call")
            self.assertNotContains(r, "explanation_by_flag")

    def test_email_page_shows_headers_and_real_link(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        r = self.c.get(f"/attempt/{sc.id}/")
        self.assertContains(r, "Show original headers")
        self.assertContains(r, 'data-real-url="')
        self.assertContains(r, "SPF")

    def test_answer_key_never_leaks_before_submission(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        html = self.c.get(f"/attempt/{sc.id}/").content.decode()
        for text in sc.answer_key["explanation_by_flag"].values():
            self.assertNotIn(text, html)

    def test_verdict_is_required(self):
        sc = self.start(self.user, "EMAIL")
        r = self.c.post(f"/scenario/submit/{sc.id}/", {"flag_urgency_language": "on"}, follow=True)
        self.assertFalse(Submission.objects.exists())
        self.assertContains(r, "Choose Phishing or Legitimate")

    def test_full_submit_and_feedback_page(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        truth = sc.answer_key["red_flags_present"]
        reasons = {f: sc.answer_key["explanation_by_flag"][f] for f in truth}
        r = self.post_answer(self.c, sc, "phishing", truth, reasons, "high")
        self.assertRedirects(r, f"/scenario/feedback/{sc.id}/", fetch_redirect_response=False)
        sub = Submission.objects.get()
        self.assertGreaterEqual(sub.total_score, 95)
        self.assertTrue(sub.verdict_correct)
        self.assertGreater(sub.xp_awarded, 90)
        page = self.c.get(f"/scenario/feedback/{sc.id}/")
        for text in ("Right call", "Where it was", "Learn more", "Ask the Analyst", sc.answer_key["evidence_by_flag"][truth[0]]):
            self.assertContains(page, text)

    def test_wrong_call_shows_banner_and_missed_flags(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        self.post_answer(self.c, sc, "legitimate")
        page = self.c.get(f"/scenario/feedback/{sc.id}/")
        self.assertContains(page, "Wrong call")
        self.assertContains(page, "Missed")

    def test_genuine_message_flow(self):
        sc = self.start(self.user, "EMAIL", verdict="legitimate")
        self.post_answer(self.c, sc, "legitimate")
        self.assertTrue(Submission.objects.get().verdict_correct)
        self.assertContains(self.c.get(f"/scenario/feedback/{sc.id}/"), "Why this one was genuine")

    def test_calling_genuine_phishing_scores_zero(self):
        sc = self.start(self.user, "EMAIL", verdict="legitimate")
        self.post_answer(self.c, sc, "phishing", ["urgency_language"])
        self.assertEqual(Submission.objects.get().total_score, 0)

    def test_flags_are_ignored_server_side_when_verdict_is_legitimate(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        self.post_answer(self.c, sc, "legitimate", sc.answer_key["red_flags_present"])
        self.assertEqual(Submission.objects.get().flagged_categories, [])

    def test_double_submit_creates_one_submission(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        self.post_answer(self.c, sc, "phishing", sc.answer_key["red_flags_present"])
        first = Submission.objects.get().total_score
        self.post_answer(self.c, sc, "phishing", [])
        self.assertEqual(Submission.objects.count(), 1)
        self.assertEqual(Submission.objects.get().total_score, first)

    def test_attempt_page_redirects_to_feedback_after_submit(self):
        sc = self.start(self.user, "EMAIL")
        self.post_answer(self.c, sc, "phishing")
        self.assertRedirects(self.c.get(f"/attempt/{sc.id}/"), f"/scenario/feedback/{sc.id}/", fetch_redirect_response=False)

    def test_other_users_cannot_see_or_submit_my_incident(self):
        sc = self.start(self.user, "EMAIL")
        oc = Client()
        login(oc, make_user("mallory"))
        self.assertEqual(oc.get(f"/attempt/{sc.id}/").status_code, 404)
        self.assertEqual(oc.post(f"/scenario/submit/{sc.id}/", {"verdict": "phishing"}).status_code, 404)
        self.post_answer(self.c, sc, "phishing")
        self.assertEqual(oc.get(f"/scenario/feedback/{sc.id}/").status_code, 404)

    def test_anonymous_cannot_reach_game_pages(self):
        sc = self.start(self.user, "EMAIL")
        anon = Client()
        for url in (f"/attempt/{sc.id}/", "/dashboard/", f"/scenario/feedback/{sc.id}/", "/leaderboard/", "/certificate/"):
            self.assertEqual(anon.get(url).status_code, 302, url)

    def test_category_stats_track_misses(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        self.post_answer(self.c, sc, "phishing", [])
        self.assertTrue(UserCategoryStats.objects.filter(user=self.user, missed_count__gt=0).exists())

    def test_replays_do_not_repeat_until_the_bank_is_used_up(self):
        seen = set()
        for _ in range(3):   # the offline bank holds 3 phishing voice incidents
            seen.add(self.start(self.user, "VOICE").content_hash)
        self.assertEqual(len(seen), 3)

    def test_analyst_requires_a_finished_incident(self):
        sc = self.start(self.user, "EMAIL")
        self.assertEqual(self.c.post(f"/scenario/analyst/{sc.id}/", {"question": "why was it fake?"}).status_code, 403)

    def test_analyst_answers_and_falls_back_to_cards(self):
        sc = self.start(self.user, "EMAIL", verdict="phishing")
        self.post_answer(self.c, sc, "phishing")
        r = self.c.post(f"/scenario/analyst/{sc.id}/", {"question": "why was the sender suspicious?"})
        self.assertIn(r.json()["source"], ("cards", "none"))
        with mock.patch("ai_engine.analyst.call_llm", return_value={"data": {"answer": "Because of the domain."}}):
            r = self.c.post(f"/scenario/analyst/{sc.id}/", {"question": "why was the sender suspicious?"})
        self.assertEqual(r.json(), {"answer": "Because of the domain.", "source": "gemini"})

    def test_analyst_is_rate_limited(self):
        sc = self.start(self.user, "EMAIL")
        self.post_answer(self.c, sc, "phishing")
        codes = [self.c.post(f"/scenario/analyst/{sc.id}/", {"question": "what should I do next?"}).status_code for _ in range(14)]
        self.assertIn(429, codes)


@NO_AI
class PoolAndGeneration(PGTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user("poolie")

    def fake_generated(self):
        from scenarios.demo_data import DEMO_SCENARIOS
        e = DEMO_SCENARIOS["email"][0]
        return {"scenario_type": "email", "persona": "general", "content": dict(e["content"], subject="Generated by Gemini"),
                "answer_key": dict(e["answer_key"], sources=["E01"]), "difficulty": 1, "model": "gemini-3.1-flash-lite",
                "used_fallback": False, "latency_ms": 900, "prompt_version": "p3.0"}

    @override_settings(GEMINI_API_KEY="k")
    def test_live_generation_is_used_and_stored_in_pool(self):
        with mock.patch("scenarios.services.generate_scenario", return_value=self.fake_generated()):
            sc = self.start(self.user, "EMAIL")
        self.assertEqual(sc.generation_source, "gemini")
        self.assertEqual(sc.model_name, "gemini-3.1-flash-lite")
        self.assertEqual(ScenarioTemplate.objects.count(), 1)

    @override_settings(GEMINI_API_KEY="k")
    def test_live_failure_falls_back_to_offline_bank(self):
        from ai_engine.llm_client import LLMUnavailable
        with mock.patch("scenarios.services.generate_scenario", side_effect=LLMUnavailable("quota")):
            sc = self.start(self.user, "EMAIL")
        self.assertEqual(sc.generation_source, "demo")

    @override_settings(GEMINI_API_KEY="k", PG_POOL_AUTOFILL=True)
    def test_pool_is_served_first_without_calling_the_model(self):
        g = self.fake_generated()
        ScenarioTemplate.objects.create(scenario_type="email", difficulty=1, verdict="phishing", content=g["content"],
                                        answer_key=g["answer_key"], content_hash="x" * 40, model_name="m")
        with mock.patch("scenarios.services.generate_scenario") as gen:
            sc = self.start(self.user, "EMAIL")
        gen.assert_not_called()
        self.assertEqual(sc.generation_source, "pool")
        self.assertEqual(ScenarioTemplate.objects.get().served_count, 1)

    def test_fill_pool_command_dry_run(self):
        from django.core.management import call_command
        call_command("fill_scenario_pool", "--dry-run", "--target", "1", verbosity=0)
        self.assertEqual(ScenarioTemplate.objects.count(), 0)

    def test_adaptive_hint_only_uses_categories_for_the_same_type(self):
        from submissions.services import get_weakest_category
        UserCategoryStats.objects.create(user=self.user, category="urgency_pressure", attempts=5, missed_count=5)
        UserCategoryStats.objects.create(user=self.user, category="domain_mismatch", attempts=5, missed_count=2)
        self.assertEqual(get_weakest_category(self.user, "email"), "domain_mismatch")
        self.assertEqual(get_weakest_category(self.user, "voice_transcript"), "urgency_pressure")
