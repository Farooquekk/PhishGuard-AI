from django.conf import settings
from django.core.management.base import BaseCommand

from ai_engine.llm_client import check_connection


class Command(BaseCommand):
    help = "Send one tiny request to each configured Gemini model and report whether it works."

    def handle(self, *args, **opts):
        if not settings.GEMINI_API_KEY:
            self.stderr.write(self.style.ERROR("GEMINI_API_KEY is not set. Add it to .env (free key: https://aistudio.google.com/app/apikey)."))
            raise SystemExit(2)
        failures = 0
        for r in check_connection():
            if r["ok"]:
                self.stdout.write(self.style.SUCCESS(f"OK    {r['model']}  ({r['latency_ms']} ms)"))
            else:
                failures += 1
                self.stdout.write(self.style.ERROR(f"FAIL  {r['model']}: {r['error']}"))
        if failures:
            self.stderr.write("At least one model failed. Check GEMINI_MODEL / GEMINI_FALLBACK_MODEL and your key.")
            raise SystemExit(1)
