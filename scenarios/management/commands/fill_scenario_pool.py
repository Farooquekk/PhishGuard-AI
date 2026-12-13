import time

from django.conf import settings
from django.core.management.base import BaseCommand

from ai_engine.attacker import generate_scenario
from ai_engine.llm_client import LLMError
from ai_engine.scenario_types import SCENARIO_TYPES
from scenarios.models import ScenarioTemplate
from scenarios.services import store_in_pool


class Command(BaseCommand):
    help = ("Pre-generate scenarios with Gemini so incidents open instantly during a demo. "
            "Paced to stay inside your requests-per-minute limit.")

    def add_arguments(self, parser):
        parser.add_argument("--target", type=int, default=None, help="scenarios per type/difficulty (default PG_POOL_TARGET)")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        if not settings.GEMINI_API_KEY and not opts["dry_run"]:
            self.stderr.write(self.style.ERROR("GEMINI_API_KEY is not set."))
            return
        target = opts["target"] or settings.PG_POOL_TARGET
        legit_each = max(0, round(target * settings.PG_LEGIT_RATE))
        gap = 60.0 / max(settings.GEMINI_RPM, 1) + 0.5
        made = failed = planned = 0
        for key, spec in SCENARIO_TYPES.items():
            for difficulty in (1, 2, 3):
                for verdict, want in (("phishing", target), ("legitimate", legit_each)):
                    have = ScenarioTemplate.objects.filter(scenario_type=spec["id"], difficulty=difficulty, verdict=verdict).count()
                    for _ in range(max(0, want - have)):
                        planned += 1
                        if opts["dry_run"]:
                            continue
                        try:
                            res = generate_scenario(key, "general", difficulty, verdict)
                            store_in_pool(spec["id"], res, verdict)
                            made += 1
                            self.stdout.write(f"  + {spec['id']} d{difficulty} {verdict} via {res['model']}")
                        except (LLMError, ValueError) as exc:
                            failed += 1
                            self.stderr.write(f"  ! {spec['id']} d{difficulty} {verdict}: {exc}")
                        time.sleep(gap)
        self.stdout.write(self.style.SUCCESS(
            f"Pool fill finished: {planned} planned, {made} created, {failed} failed. Pool size: {ScenarioTemplate.objects.count()}"))
