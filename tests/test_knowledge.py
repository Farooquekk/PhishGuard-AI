import random

from django.test import TestCase

from knowledge import retriever
from knowledge.cards_data import CARDS
from knowledge.models import KnowledgeChunk
from tests.helpers import load_cards


class Cards(TestCase):
    @classmethod
    def setUpTestData(cls):
        load_cards()

    def test_there_are_59_unique_cards(self):
        self.assertEqual(len(CARDS), 59)
        self.assertEqual(KnowledgeChunk.objects.count(), 59)
        self.assertEqual(len({c.cid for c in KnowledgeChunk.objects.all()}), 59)

    def test_every_card_has_text_and_a_source(self):
        for c in KnowledgeChunk.objects.all():
            self.assertGreater(len(c.text), 60, c.cid)
            self.assertTrue(c.source_url.startswith("https://"), c.cid)
            self.assertTrue(c.scenario_types, c.cid)

    def test_every_attack_type_has_enough_cards(self):
        for t in ("email", "voice_transcript", "deepfake_sim", "qr_code", "social_media"):
            n = sum(1 for c in KnowledgeChunk.objects.all() if t in c.scenario_types)
            self.assertGreaterEqual(n, 8, t)

    def test_retrieval_is_filtered_to_the_attack_type(self):
        for _ in range(10):
            for c in retriever.retrieve("qr_code", "scan sticker", k=4):
                self.assertTrue("qr_code" in c["scenario_types"] or "all" in c["scenario_types"])

    def test_category_boost_finds_the_matching_card(self):
        res = retriever.search("", type_id="email", categories=["suspicious_attachment"], k=3, rng=random.Random(1))
        self.assertTrue(any("suspicious_attachment" in c["categories"] for c in res))

    def test_keyword_query_finds_relevant_card(self):
        res = retriever.search("gift cards payment", type_id="voice_transcript", k=2, rng=random.Random(1))
        self.assertTrue(any("gift" in c["text"].lower() for c in res))

    def test_cards_by_ids_keeps_order(self):
        got = retriever.cards_by_ids(["Q02", "E01"])
        self.assertEqual([c["cid"] for c in got], ["Q02", "E01"])

    def test_retrieval_without_cards_returns_empty_not_error(self):
        KnowledgeChunk.objects.all().delete()
        retriever._cache.update(sig=None, index=None)
        self.assertEqual(retriever.retrieve("email", "anything"), [])

    def test_ingest_command_is_idempotent(self):
        from django.core.management import call_command
        call_command("ingest_knowledge", verbosity=0)
        call_command("ingest_knowledge", verbosity=0)
        self.assertEqual(KnowledgeChunk.objects.count(), 59)
