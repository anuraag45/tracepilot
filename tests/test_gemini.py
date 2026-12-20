from io import BytesIO
import json
from urllib.error import HTTPError

import pytest

from research.gemini import Gemini, MODEL, ProviderError
from research.ranking import validate_response


def configuration():
    return {"LLM_PROVIDER": "gemini", "LLM_MODEL": MODEL, "LLM_API_KEY": "fixture-key",
            "LLM_BUDGET_USD": "0", "GEMINI_FREE_TIER_ONLY": "true",
            "GEMINI_REQUESTS_PER_MINUTE": "3", "GEMINI_REQUESTS_PER_DAY": "2"}


class Clock:
    now = 100_000

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Fixture:
    def __init__(self):
        self.calls = []
        self.limited = False

    def open(self, request, timeout):
        self.calls.append(request)
        if self.limited:
            raise HTTPError(request.full_url, 429, "fixture", {"Retry-After": "90"}, BytesIO())
        if request.data is None:
            return BytesIO(b'{"supportedGenerationMethods":["generateContent"]}')
        value = {"ranking": [{"service": "api", "confidence": 0.6, "reason": "Metric shifted",
                              "evidence_refs": ["E-api-1"]}]}
        return BytesIO(json.dumps({
            "candidates": [{"content": {"parts": [{"text": json.dumps(value)}]}}],
            "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 8},
        }).encode())


def test_free_tier_guard(tmp_path):
    config = configuration()
    config["GEMINI_FREE_TIER_ONLY"] = "false"
    with pytest.raises(ProviderError, match="free_tier_project_unconfirmed"):
        Gemini(tmp_path / "quota", config)


def test_fixture_generation_throttle_and_daily_resumption(tmp_path):
    clock, fixture = Clock(), Fixture()
    path = tmp_path / "quota"
    client = Gemini(path, configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    client.available()
    result = client.generate([{"service": "api", "evidence": [{"id": "E-api-1"}]}])
    assert validate_response(result.text, ["api"], {"api": {"E-api-1"}}).fallback is None
    assert result.input_tokens == 12
    resumed = Gemini(path, configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    resumed.generate([])
    assert clock.now == 100_020
    with pytest.raises(ProviderError, match="local_daily_quota"):
        resumed.generate([])
    assert len(fixture.calls) == 3
    assert "responseJsonSchema" in json.loads(fixture.calls[1].data)["generationConfig"]


def test_provider_cooldown_survives_restart(tmp_path):
    clock, fixture = Clock(), Fixture()
    fixture.limited = True
    client = Gemini(tmp_path / "quota", configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    with pytest.raises(ProviderError, match="provider_quota_paused"):
        client.generate([])
    resumed = Gemini(tmp_path / "quota", configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    with pytest.raises(ProviderError, match="provider_quota_paused"):
        resumed.generate([])
    assert len(fixture.calls) == 1
