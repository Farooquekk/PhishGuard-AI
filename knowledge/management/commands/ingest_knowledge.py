from django.core.management.base import BaseCommand

from knowledge.cards_data import CARDS, SOURCES
from knowledge.models import KnowledgeChunk


class Command(BaseCommand):
    help = "Load (or refresh) the training cards into the database. Safe to run repeatedly."

    def handle(self, *args, **options):
        created = updated = 0
        for cid, title, text, types, cats, src in CARDS:
            label, url = SOURCES[src]
            _, was_created = KnowledgeChunk.objects.update_or_create(
                cid=cid,
                defaults={"title": title, "text": text, "scenario_types": types,
                          "categories": cats, "source_label": label, "source_url": url},
            )
            created += was_created
            updated += (not was_created)
        self.stdout.write(self.style.SUCCESS(
            f"Knowledge cards ready: {len(CARDS)} total ({created} new, {updated} refreshed)."))
