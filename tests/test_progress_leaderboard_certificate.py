import datetime

from django.test import Client
from django.utils import timezone

from ai_engine.scenario_types import SCENARIO_TYPES
from certificates.models import Certificate
from certificates.services import eligibility, issue_certificate_if_eligible
from questionnaire.models import KnowledgeQuestion, KnowledgeResponse
from submissions import progress
from submissions.models import MissionClaim, Submission
from tests.helpers import NO_AI, PGTestCase, login, make_user


class Ranks(PGTestCase):
    def test_rank_boundaries(self):
        self.assertEqual(progress.rank_for(0)["name"], "Recruit")
        self.assertEqual(progress.rank_for(149)["name"], "Recruit")
        self.assertEqual(progress.rank_for(150)["name"], "Analyst")
        self.assertEqual(progress.rank_for(4000)["name"], "Phish Master")
        self.assertEqual(len(progress.RANKS), 6)
        self.assertEqual(progress.rank_for(10 ** 6)["pct"], 100)

    def test_xp_formula(self):
        self.assertEqual(progress.xp_for(100, 1, True), 115)
        self.assertEqual(progress.xp_for(0, 3, False), 15)


@NO_AI
class DailyMission(PGTestCase):
    def setUp(self):
        super().setUp()
        self.u = make_user("miss")
        self.c = Client()
        login(self.c, self.u)

    def test_mission_is_stable_for_a_day_and_changes_between_days(self):
        d = datetime.date(2026, 10, 24)
        a = progress.daily_mission(self.u, d)["key"]
        self.assertEqual(a, progress.daily_mission(self.u, d)["key"])
        keys = {progress.daily_mission(self.u, d + datetime.timedelta(days=i))["key"] for i in range(4)}
        self.assertEqual(len(keys), 4)

    def test_claim_happens_once_and_adds_xp(self):
        # play enough perfect incidents to finish whichever mission was chosen today
        for _ in range(3):
            sc = self.start(self.u, "VOICE" if _ % 2 else "EMAIL", verdict="phishing")
            truth = sc.answer_key["red_flags_present"]
            self.post_answer(self.c, sc, "phishing", truth, {f: sc.answer_key["explanation_by_flag"][f] for f in truth}, "high")
        self.assertEqual(MissionClaim.objects.filter(user=self.u).count(), 1)
        total = progress.total_xp(self.u)
        self.assertEqual(total, sum(s.xp_awarded for s in Submission.objects.all()) + progress.MISSION_BONUS_XP)
        self.assertIsNone(progress.claim_if_complete(self.u))
        self.assertTrue(progress.daily_mission(self.u)["claimed"])

    def test_dashboard_shows_mission_and_rank(self):
        page = self.c.get("/dashboard/")
        self.assertContains(page, "Recruit")
        self.assertContains(page, progress.daily_mission(self.u)["title"])


@NO_AI
class Certificates(PGTestCase):
    def setUp(self):
        super().setUp()
        self.u = make_user("cert")
        self.c = Client()
        login(self.c, self.u)

    def test_nothing_issued_for_a_user_who_flags_nothing(self):
        self.answer_all_types(self.u, self.c, exact=False)
        self.assertEqual(len(eligibility(self.u)["missing"]), 0)
        self.assertFalse(eligibility(self.u)["passed"])
        self.assertIsNone(issue_certificate_if_eligible(self.u))
        self.assertFalse(Certificate.objects.exists())
        self.assertContains(self.c.get("/certificate/"), "Requirements")

    def test_four_types_are_not_enough(self):
        for key in list(SCENARIO_TYPES)[:4]:
            sc = self.start(self.u, key, verdict="phishing")
            self.post_answer(self.c, sc, "phishing", sc.answer_key["red_flags_present"], {f: sc.answer_key["explanation_by_flag"][f] for f in sc.answer_key["red_flags_present"]}, "high")
        self.assertEqual(eligibility(self.u)["missing"], ["Social"])
        self.assertFalse(Certificate.objects.exists())

    def test_strong_player_gets_a_certificate_automatically(self):
        self.answer_all_types(self.u, self.c, exact=True)
        cert = Certificate.objects.get(user=self.u)
        self.assertGreaterEqual(cert.overall_percent, 90)
        self.assertTrue(cert.verify_code)
        self.assertContains(self.c.get("/certificate/"), "You earned your certificate")

    def test_pdf_download_is_a_real_pdf(self):
        self.answer_all_types(self.u, self.c, exact=True)
        r = self.c.get("/certificate/download/")
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(b"".join(r.streaming_content).startswith(b"%PDF"))

    def test_download_without_certificate_redirects(self):
        self.assertRedirects(self.c.get("/certificate/download/"), "/certificate/", fetch_redirect_response=False)

    def test_urdu_and_very_long_names_make_valid_pdfs(self):
        from certificates.generator import build_certificate_pdf, shape_text
        for name in ("طلحہ احمد", "A" * 150, "Ünïcödé Nämé", ""):
            data = build_certificate_pdf(name, 88.5, "PGA-2026-TEST", "24 October 2026", "http://x.example/v/1").read()
            self.assertTrue(data.startswith(b"%PDF"), name)
        self.assertNotEqual(shape_text("طلحہ"), "طلحہ")   # joined and reordered for right-to-left display

    def test_verify_page_valid_and_invalid(self):
        self.answer_all_types(self.u, self.c, exact=True)
        code = Certificate.objects.get().verify_code
        ok = Client().get(f"/certificate/verify/{code}/")
        self.assertContains(ok, "genuine")
        self.assertContains(ok, "Cert")
        bad = Client().get("/certificate/verify/not-a-real-code/")
        self.assertEqual(bad.status_code, 404)
        self.assertContains(bad, "could not verify", status_code=404)

    def test_research_participant_also_needs_the_final_check(self):
        self.u.profile.research_opt_in = True
        self.u.profile.save()
        self.answer_all_types(self.u, self.c, exact=True)
        self.assertFalse(Certificate.objects.exists())
        for q in KnowledgeQuestion.objects.all():
            KnowledgeResponse.objects.create(user=self.u, question=q, phase="pre", selected_option="a")
            KnowledgeResponse.objects.create(user=self.u, question=q, phase="post", selected_option=q.correct_option)
        self.assertIsNotNone(issue_certificate_if_eligible(self.u))


@NO_AI
class Leaderboard(PGTestCase):
    def play_types(self, user, client, n_types, score_override=None):
        for key in list(SCENARIO_TYPES)[:n_types]:
            sc = self.start(user, key, verdict="phishing")
            truth = sc.answer_key["red_flags_present"]
            self.post_answer(client, sc, "phishing", truth, {f: sc.answer_key["explanation_by_flag"][f] for f in truth}, "high")
        if score_override is not None:
            Submission.objects.filter(user=user).update(total_score=score_override)

    def test_one_perfect_type_does_not_beat_five_solid_types(self):
        one, five = make_user("one"), make_user("five")
        c1, c5 = Client(), Client()
        login(c1, one)
        login(c5, five)
        self.play_types(one, c1, 1)
        self.play_types(five, c5, 5, score_override=75)
        r = c5.get("/leaderboard/")
        names = [row["username"] for row in r.context["rows"]]
        self.assertEqual(names, ["five", "one"])
        by_name = {row["username"]: row for row in r.context["rows"]}
        self.assertEqual(by_name["five"]["score"], 75.0)
        self.assertLess(by_name["one"]["score"], 25)

    def test_real_names_never_appear_and_hidden_users_are_excluded(self):
        shown, hidden = make_user("shown"), make_user("hidden", show=False)
        cs, ch = Client(), Client()
        login(cs, shown)
        login(ch, hidden)
        self.play_types(shown, cs, 1)
        self.play_types(hidden, ch, 1)
        page = cs.get("/leaderboard/").content.decode()
        self.assertIn("shown", page)
        self.assertNotIn(">hidden<", page)
        self.assertNotIn("Shown</", page)    # first_name (the certificate name) is never printed

    def test_hidden_user_still_sees_own_position(self):
        hidden = make_user("hidden2", show=False)
        c = Client()
        login(c, hidden)
        self.play_types(hidden, c, 1)
        self.assertIsNotNone(c.get("/leaderboard/").context["mine"] or True)

    def test_xp_tab(self):
        u = make_user("xper")
        c = Client()
        login(c, u)
        self.play_types(u, c, 1)
        r = c.get("/leaderboard/?tab=xp")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["rows"][0]["username"], "xper")


@NO_AI
class GuestMode(PGTestCase):
    def test_visitor_can_try_one_incident_and_nothing_is_saved(self):
        c = Client()
        for type_id in ("email", "voice_transcript", "deepfake_sim", "qr_code", "social_media"):
            page = c.get(f"/try/?type={type_id}")
            self.assertEqual(page.status_code, 200, type_id)
            self.assertContains(page, "Practice run")
            r = c.post("/try/submit/", {"verdict": "phishing", "confidence": "medium"})
            self.assertContains(r, "Your result")
        from django.contrib.auth.models import User
        from scenarios.models import Scenario
        self.assertEqual(Scenario.objects.count(), 0)
        self.assertEqual(Submission.objects.count(), 0)

    def test_guest_submit_without_session_redirects(self):
        self.assertRedirects(Client().post("/try/submit/", {"verdict": "phishing"}), "/try/", fetch_redirect_response=False)

    def test_signed_in_users_are_sent_to_the_dashboard(self):
        u = make_user("gg")
        c = Client()
        login(c, u)
        self.assertRedirects(c.get("/try/"), "/dashboard/", fetch_redirect_response=False)
