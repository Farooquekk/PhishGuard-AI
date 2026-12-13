import time
from unittest import mock

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings

from ai_engine import llm_client
from ai_engine.llm_client import LLMUnavailable, ModelConfigError, call_llm
from ai_engine.rate_limiter import RateLimiter, RetryableError, SlotUnavailable, with_retry


def ok_response(text='{"ok": true}'):
    r = mock.Mock(status_code=200, ok=True, headers={})
    r.json.return_value = {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]}
    return r


def err_response(code, text="boom", headers=None):
    return mock.Mock(status_code=code, ok=False, text=text, headers=headers or {})


@override_settings(GEMINI_API_KEY="SECRET-KEY-123", GEMINI_MODEL="primary-model", GEMINI_FALLBACK_MODEL="backup-model",
                   GEMINI_RPM=1000, GEMINI_DAILY_CAP=0)
class GeminiClient(TestCase):
    def setUp(self):
        cache.clear()
        llm_client._limiters.clear()

    def test_success_parses_json_and_reports_model(self):
        with mock.patch("ai_engine.llm_client.requests.post", return_value=ok_response('```json\n{"a": 1}\n```')) as post:
            res = call_llm("sys", "user")
        self.assertEqual(res["data"], {"a": 1})
        self.assertEqual(res["model"], "primary-model")
        self.assertFalse(res["used_fallback"])

    def test_api_key_is_sent_in_a_header_never_in_the_url(self):
        with mock.patch("ai_engine.llm_client.requests.post", return_value=ok_response()) as post:
            call_llm("sys", "user")
        url = post.call_args[0][0]
        self.assertNotIn("SECRET-KEY-123", url)
        self.assertNotIn("key=", url)
        self.assertEqual(post.call_args[1]["headers"]["x-goog-api-key"], "SECRET-KEY-123")
        self.assertIn("primary-model", url)

    def test_retired_primary_model_falls_back_and_is_logged_loudly(self):
        responses = [err_response(404, "model primary-model is not found"), ok_response()]
        with mock.patch("ai_engine.llm_client.requests.post", side_effect=responses):
            with self.assertLogs("ai_engine.llm_client", level="ERROR") as logs:
                res = call_llm("sys", "user")
        self.assertEqual(res["model"], "backup-model")
        self.assertTrue(res["used_fallback"])
        self.assertTrue(any("CONFIG ERROR" in line for line in logs.output))

    def test_both_models_bad_raises_unavailable_without_leaking_key(self):
        with mock.patch("ai_engine.llm_client.requests.post", return_value=err_response(400, "bad SECRET-KEY-123 model")):
            with self.assertRaises(LLMUnavailable) as ctx:
                call_llm("sys", "user")
        self.assertNotIn("SECRET-KEY-123", str(ctx.exception))

    def test_rate_limit_retries_then_succeeds(self):
        responses = [err_response(429, headers={"Retry-After": "1"}), ok_response()]
        with mock.patch("ai_engine.llm_client.requests.post", side_effect=responses), \
             mock.patch("ai_engine.rate_limiter.time.sleep") as sleeper:
            res = call_llm("sys", "user")
        self.assertEqual(res["model"], "primary-model")
        sleeper.assert_called()

    def test_network_error_message_has_no_url(self):
        exc = requests.ConnectionError("Max retries exceeded with url: /v1beta/models/x:generateContent?key=SECRET-KEY-123")
        with mock.patch("ai_engine.llm_client.requests.post", side_effect=exc), \
             mock.patch("ai_engine.rate_limiter.time.sleep"):
            with self.assertRaises(LLMUnavailable) as ctx:
                call_llm("sys", "user")
        self.assertNotIn("SECRET-KEY-123", str(ctx.exception))

    def test_non_json_reply_is_an_error_not_a_crash(self):
        with mock.patch("ai_engine.llm_client.requests.post", return_value=ok_response("sorry, no json here")):
            with self.assertRaises(LLMUnavailable):
                call_llm("sys", "user")

    def test_circuit_breaker_opens_after_repeated_failures(self):
        with mock.patch("ai_engine.llm_client.requests.post", return_value=err_response(401)) as post:
            for _ in range(llm_client.BREAKER_THRESHOLD):
                with self.assertRaises(LLMUnavailable):
                    call_llm("s", "u")
            calls_before = post.call_count
            with self.assertRaises(LLMUnavailable) as ctx:
                call_llm("s", "u")
        self.assertIn("circuit breaker", str(ctx.exception))
        self.assertEqual(post.call_count, calls_before)

    @override_settings(GEMINI_API_KEY="")
    def test_no_key_means_unavailable_without_network(self):
        with mock.patch("ai_engine.llm_client.requests.post") as post:
            with self.assertRaises(LLMUnavailable):
                call_llm("s", "u")
        post.assert_not_called()

    def test_check_connection_reports_each_model(self):
        with mock.patch("ai_engine.llm_client.requests.post", side_effect=[ok_response(), err_response(404, "gone")]):
            results = llm_client.check_connection()
        self.assertEqual([r["ok"] for r in results], [True, False])
        self.assertEqual([r["model"] for r in results], ["primary-model", "backup-model"])


class Limiter(TestCase):
    def test_minute_limit_blocks_without_long_sleep(self):
        lim = RateLimiter(2, 0)
        lim.wait_for_slot(0.1)
        lim.wait_for_slot(0.1)
        started = time.monotonic()
        with self.assertRaises(SlotUnavailable):
            lim.wait_for_slot(0.2)
        self.assertLess(time.monotonic() - started, 1.5)

    def test_daily_cap(self):
        lim = RateLimiter(100, 2)
        lim.wait_for_slot()
        lim.wait_for_slot()
        with self.assertRaises(SlotUnavailable):
            lim.wait_for_slot()

    def test_with_retry_gives_up_on_client_errors(self):
        calls = []
        def fn():
            calls.append(1)
            raise RetryableError(400, "bad")
        with self.assertRaises(RetryableError):
            with_retry(fn, sleep=lambda s: None)
        self.assertEqual(len(calls), 1)
