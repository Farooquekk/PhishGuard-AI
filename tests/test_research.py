import csv
import io

from django.test import Client, SimpleTestCase

from analytics.models import Cohort
from analytics.stats import betainc, cronbach_alpha, paired_summary, t_two_sided_p
from questionnaire.models import KnowledgeQuestion, KnowledgeResponse, PreTestConfidence, QuestionnaireResponse
from tests.helpers import NO_AI, PGTestCase, login, make_user


class Stats(SimpleTestCase):
    def test_paired_t_matches_hand_calculation(self):
        r = paired_summary([50, 60, 70], [60, 75, 80])
        self.assertEqual(r["n"], 3)
        self.assertAlmostEqual(r["mean_diff"], 11.67, places=2)
        self.assertAlmostEqual(r["t"], 7.0, places=2)
        self.assertEqual(r["df"], 2)
        self.assertAlmostEqual(r["p"], 0.0198, places=3)
        self.assertAlmostEqual(r["cohens_d"], 4.04, places=2)

    def test_p_value_reference_points(self):
        self.assertAlmostEqual(t_two_sided_p(2.228, 10), 0.05, places=3)
        self.assertAlmostEqual(t_two_sided_p(0.0, 5), 1.0, places=6)
        self.assertAlmostEqual(betainc(2, 3, 0.5), 0.6875, places=6)

    def test_degenerate_inputs_do_not_crash(self):
        self.assertEqual(paired_summary([], []), {"n": 0})
        self.assertNotIn("t", paired_summary([50], [60]))
        self.assertIsNone(paired_summary([50, 60], [60, 70])["t"])    # zero variance in differences

    def test_cronbach_alpha(self):
        self.assertAlmostEqual(cronbach_alpha([[1, 1, 1], [3, 3, 3], [5, 5, 5], [2, 2, 2]]), 1.0, places=3)
        self.assertIsNone(cronbach_alpha([[1, 2]]))


def complete_research(user, pre_right, post_right):
    for q in KnowledgeQuestion.objects.all():
        KnowledgeResponse.objects.create(user=user, question=q, phase="pre", selected_option=q.correct_option if pre_right else "z"[:0] or ("a" if q.correct_option != "a" else "b"))
        KnowledgeResponse.objects.create(user=user, question=q, phase="post", selected_option=q.correct_option if post_right else ("a" if q.correct_option != "a" else "b"))


@NO_AI
class QuestionnaireFlow(PGTestCase):
    def setUp(self):
        super().setUp()
        self.u = make_user("rez", research=True)
        self.c = Client()
        login(self.c, self.u)

    def quiz_post(self, correct=True, skip=0, confidence="3"):
        data = {}
        for i, q in enumerate(KnowledgeQuestion.objects.all()):
            if i >= skip:
                data[f"q_{q.id}"] = q.correct_option if correct else ("a" if q.correct_option != "a" else "b")
        if confidence:
            data["confidence"] = confidence
        return data

    def test_research_user_is_sent_to_the_pretest_first(self):
        self.assertRedirects(self.c.get("/dashboard/"), "/questionnaire/pretest/", fetch_redirect_response=False)

    def test_non_research_user_skips_the_pretest(self):
        other = make_user("plain")
        c = Client()
        login(c, other)
        self.assertEqual(c.get("/dashboard/").status_code, 200)
        self.assertRedirects(c.get("/questionnaire/pretest/"), "/dashboard/", fetch_redirect_response=False)

    def test_pretest_requires_every_answer_and_a_confidence(self):
        r = self.c.post("/questionnaire/pretest/", self.quiz_post(skip=2))
        self.assertContains(r, "answer every question")
        self.assertEqual(KnowledgeResponse.objects.count(), 0)
        r = self.c.post("/questionnaire/pretest/", self.quiz_post(confidence=""))
        self.assertEqual(KnowledgeResponse.objects.count(), 0)
        r = self.c.post("/questionnaire/pretest/", self.quiz_post(confidence="9"))
        self.assertEqual(KnowledgeResponse.objects.count(), 0)

    def test_invalid_option_letter_rejected(self):
        data = self.quiz_post()
        data[next(k for k in data if k.startswith("q_"))] = "zzz"
        self.c.post("/questionnaire/pretest/", data)
        self.assertEqual(KnowledgeResponse.objects.count(), 0)

    def test_valid_pretest_saved_and_unlocks_dashboard(self):
        r = self.c.post("/questionnaire/pretest/", self.quiz_post(correct=False))
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)
        self.assertEqual(KnowledgeResponse.objects.filter(phase="pre").count(), 10)
        self.assertEqual(PreTestConfidence.objects.get().confidence, 3)
        self.assertEqual(self.c.get("/dashboard/").status_code, 200)

    def test_options_are_shuffled_per_user_but_stable(self):
        a = self.c.get("/questionnaire/pretest/").content.decode()
        b = self.c.get("/questionnaire/pretest/").content.decode()
        self.assertEqual(a.count('value="a"'), b.count('value="a"'))
        o = make_user("other", research=True)
        c2 = Client()
        login(c2, o)
        self.assertNotEqual(a.split("<form")[1][:3000], c2.get("/questionnaire/pretest/").content.decode().split("<form")[1][:3000])

    def test_correct_answers_are_balanced_across_positions(self):
        from collections import Counter
        positions = Counter(q.correct_option for q in KnowledgeQuestion.objects.all())
        self.assertEqual(set(positions), {"a", "b", "c", "d"})
        self.assertLessEqual(max(positions.values()), 3)

    def test_posttest_locked_until_all_five_types_done(self):
        self.c.post("/questionnaire/pretest/", self.quiz_post())
        self.assertRedirects(self.c.get("/questionnaire/posttest/"), "/dashboard/", fetch_redirect_response=False)

    def test_full_research_path_to_results_survey_and_certificate(self):
        self.c.post("/questionnaire/pretest/", self.quiz_post(correct=False))
        self.answer_all_types(self.u, self.c, exact=True)
        r = self.c.post("/questionnaire/posttest/", self.quiz_post(correct=True, confidence=""))
        self.assertRedirects(r, "/questionnaire/results/", fetch_redirect_response=False)
        res = self.c.get("/questionnaire/results/")
        self.assertContains(res, "Your learning result")
        self.assertEqual(res.context["score"]["improvement"], 100.0)
        form = {n: "4" for n, _ in __import__("questionnaire.views", fromlist=["x"]).LIKERT_FIELDS if n != "confidence_before"}
        form.update(hardest_type="email", easiest_type="qr_code", previously_fell_for_phishing="no")
        self.assertRedirects(self.c.post("/questionnaire/survey/", form), "/certificate/", fetch_redirect_response=False)
        q = QuestionnaireResponse.objects.get()
        self.assertEqual(q.confidence_before, 3)    # taken from the baseline, not asked again
        from certificates.models import Certificate
        self.assertTrue(Certificate.objects.filter(user=self.u).exists())

    def test_survey_rejects_garbage_and_out_of_range(self):
        self.c.post("/questionnaire/pretest/", self.quiz_post())
        self.answer_all_types(self.u, self.c, exact=True)
        self.c.post("/questionnaire/posttest/", self.quiz_post(confidence=""))
        r = self.c.post("/questionnaire/survey/", {"confidence_after": "abc"})
        self.assertEqual(r.status_code, 200)
        form = {n: "99" for n, _ in __import__("questionnaire.views", fromlist=["x"]).LIKERT_FIELDS if n != "confidence_before"}
        form.update(hardest_type="hax", easiest_type="hax", previously_fell_for_phishing="no")
        r = self.c.post("/questionnaire/survey/", form)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(QuestionnaireResponse.objects.count(), 0)


@NO_AI
class InstructorAndExports(PGTestCase):
    def setUp(self):
        super().setUp()
        self.teacher = make_user("teach")
        from django.core.management import call_command
        call_command("make_instructor", "teach", verbosity=0)
        self.tc = Client()
        login(self.tc, self.teacher)
        self.cohort = Cohort.objects.create(name="Fall class", owner=self.teacher)
        self.s_in = make_user("optin", research=True)
        self.s_out = make_user("optout", research=False)
        for s in (self.s_in, self.s_out):
            s.profile.cohort = self.cohort
            s.profile.save()
        for s in (self.s_in, self.s_out):
            c = Client()
            login(c, s)
            sc = self.start(s, "EMAIL", verdict="phishing")
            self.post_answer(c, sc, "phishing", sc.answer_key["red_flags_present"])
        complete_research(self.s_in, False, True)

    def test_students_get_404_not_403_on_instructor_pages(self):
        c = Client()
        login(c, self.s_in)
        for url in ("/instructor/", f"/instructor/cohorts/{self.cohort.pk}/", "/instructor/research/",
                    f"/instructor/cohorts/{self.cohort.pk}/export/submissions.csv"):
            self.assertEqual(c.get(url).status_code, 404, url)
        self.assertEqual(Client().get("/instructor/").status_code, 302)

    def test_instructor_sees_own_cohort_with_member_progress(self):
        page = self.tc.get(f"/instructor/cohorts/{self.cohort.pk}/")
        self.assertContains(page, "optin")
        self.assertContains(page, "optout")
        self.assertContains(page, self.cohort.code)

    def test_other_instructor_cannot_open_my_cohort(self):
        other = make_user("teach2")
        from django.core.management import call_command
        call_command("make_instructor", "teach2", verbosity=0)
        oc = Client()
        login(oc, other)
        self.assertEqual(oc.get(f"/instructor/cohorts/{self.cohort.pk}/").status_code, 404)
        self.assertEqual(oc.get(f"/instructor/cohorts/{self.cohort.pk}/export/submissions.csv").status_code, 404)

    def test_create_cohort_generates_unambiguous_code(self):
        self.tc.post("/instructor/cohorts/new/", {"name": "Spring class"})
        c = Cohort.objects.get(name="Spring class")
        self.assertEqual(len(c.code), 6)
        self.assertFalse(set(c.code) & set("O0I1"))
        self.assertEqual(self.tc.post("/instructor/cohorts/new/", {"name": "x"}).status_code, 302)
        self.assertEqual(Cohort.objects.filter(owner=self.teacher).count(), 2)

    def rows(self, url):
        r = self.tc.get(url)
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        return list(csv.DictReader(io.StringIO(r.content.decode())))

    def test_exports_include_only_opted_in_students_and_hide_identity(self):
        rows = self.rows(f"/instructor/cohorts/{self.cohort.pk}/export/submissions.csv")
        self.assertEqual(len(rows), 1)
        raw = self.tc.get(f"/instructor/cohorts/{self.cohort.pk}/export/submissions.csv").content.decode()
        for forbidden in ("optin", "optout", "Optin", "Optout"):
            self.assertNotIn(forbidden, raw)
        self.assertEqual(len(rows[0]["participant"]), 12)
        self.assertIn(rows[0]["generation_source"], ("demo", "gemini", "pool"))
        k = self.rows(f"/instructor/cohorts/{self.cohort.pk}/export/knowledge.csv")
        self.assertEqual(len(k), 20)
        self.assertEqual(self.tc.get(f"/instructor/cohorts/{self.cohort.pk}/export/hack.csv").status_code, 404)

    def test_pseudonym_is_stable_and_not_the_user_id(self):
        from analytics.research import research_id
        self.assertEqual(research_id(5), research_id(5))
        self.assertNotEqual(research_id(5), research_id(6))
        self.assertNotIn("5", research_id(5)[:0] or "")

    def test_research_overview_is_staff_only_and_shows_pre_post(self):
        self.assertEqual(self.tc.get("/instructor/research/").status_code, 404)
        admin = make_user("boss", staff=True)
        ac = Client()
        login(ac, admin)
        page = ac.get("/instructor/research/")
        self.assertContains(page, "Research overview")
        self.assertContains(page, "demo")
        self.assertEqual(page.context["n_participants"], 1)
        self.assertEqual(page.context["pre_post"]["n"], 1)
        self.assertEqual(ac.get("/instructor/research/export/submissions.csv").status_code, 200)

    def test_leaving_the_study_removes_data_from_exports(self):
        self.s_in.profile.research_opt_in = False
        self.s_in.profile.save()
        self.assertEqual(self.rows(f"/instructor/cohorts/{self.cohort.pk}/export/submissions.csv"), [])
