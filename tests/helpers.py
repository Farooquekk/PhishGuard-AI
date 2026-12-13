import datetime
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from ai_engine.scenario_types import SCENARIO_TYPES, TYPE_BY_ID
from knowledge.cards_data import CARDS, SOURCES
from knowledge.models import KnowledgeChunk
from questionnaire.models import KnowledgeQuestion, KnowledgeResponse
from scenarios.models import Scenario
from scenarios.services import create_scenario
from submissions.models import Submission

NO_AI = override_settings(GEMINI_API_KEY="", PG_POOL_AUTOFILL=False, PG_LEGIT_RATE=0.0,
                          CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "t"}})


def load_cards():
    for cid, title, text, types, cats, src in CARDS:
        label, url = SOURCES[src]
        KnowledgeChunk.objects.update_or_create(cid=cid, defaults=dict(
            title=title, text=text, scenario_types=types, categories=cats, source_label=label, source_url=url))


def load_questions():
    from questionnaire.management.commands.seed_knowledge_questions import Command
    Command().handle()


def make_user(name="alice", research=False, show=True, staff=False):
    u = User.objects.create_user(name, password="Str0ng-pass-123", first_name=name.title(), is_staff=staff)
    u.profile.research_opt_in = research
    u.profile.show_on_leaderboard = show
    u.profile.save()
    return u


def login(client, user):
    assert client.login(username=user.username, password="Str0ng-pass-123")


class PGTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        load_cards()
        load_questions()

    def setUp(self):
        cache.clear()

    def start(self, user, type_key="EMAIL", verdict=None):
        """Create a scenario from the offline bank (no network)."""
        sc = create_scenario(user, type_key)
        if verdict:
            from scenarios.demo_data import DEMO_SCENARIOS
            type_id = SCENARIO_TYPES[type_key]["id"]
            entry = next(e for e in DEMO_SCENARIOS[type_id] if e["answer_key"]["verdict"] == verdict)
            sc.content, sc.answer_key, sc.verdict = entry["content"], entry["answer_key"], verdict
            sc.save()
        return sc

    def post_answer(self, client, scenario, verdict="phishing", flags=None, reasons=None, confidence="medium"):
        data = {"verdict": verdict, "confidence": confidence}
        for f in flags or []:
            data[f"flag_{f}"] = "on"
            data[f"reason_{f}"] = (reasons or {}).get(f, "")
        return client.post(f"/scenario/submit/{scenario.id}/", data)

    def answer_all_types(self, user, client, exact=True):
        out = []
        for key in SCENARIO_TYPES:
            sc = self.start(user, key, verdict="phishing")
            truth = sc.answer_key["red_flags_present"] if exact else []
            reasons = {f: sc.answer_key["explanation_by_flag"][f] for f in truth}
            self.post_answer(client, sc, "phishing", truth, reasons, "high")
            out.append(sc)
        return out
