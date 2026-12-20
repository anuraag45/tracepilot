"""Free-tier Gemini structured generation and shared local quota accounting."""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

from research.evidence import SYSTEM_PROMPT

MODEL = "gemini-3.5-flash-lite"
PACIFIC = ZoneInfo("America/Los_Angeles")
MAX_RPM, MAX_TPM, MAX_RPD = 12, 200_000, 450
BASE = "https://generativelanguage.googleapis.com/v1beta"
SCHEMA = {
    "type": "object", "required": ["ranking"], "properties": {
        "ranking": {"type": "array", "items": {"type": "object", "properties": {
            "service": {"type": "string"}, "confidence": {"type": "number"},
            "evidence_refs": {"type": "array", "items": {"type": "string"}},
            "reason": {"type": "string"},
        }, "required": ["service", "confidence", "evidence_refs", "reason"]}},
    },
}


class ProviderError(Exception):
    """Only safe, local diagnostic codes are propagated and logged."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Generation:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    model_version: str | None


def private_config(path=Path(".env")):
    names = {"LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BUDGET_USD",
             "GEMINI_FREE_TIER_ONLY", "GEMINI_REQUESTS_PER_MINUTE", "GEMINI_REQUESTS_PER_DAY",
             "GEMINI_TOKENS_PER_MINUTE"}
    values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if re.match(r"^[A-Z_]+=", line) is None:
                continue
            key, val = line.split("=", 1)
            if key in names:
                values[key] = val.strip().strip("\"'")
    return {key: os.environ.get(key, values.get(key, "")) for key in names}


class Gemini:
    def __init__(self, quota_db, config=None, *, clock=time.time, sleep=time.sleep, opener=None,
                 run_id="interactive"):
        config = private_config() if config is None else config
        self.key = config.get("LLM_API_KEY", "")
        if not self.key:
            raise ProviderError("missing_private_key")
        if config.get("LLM_PROVIDER") != "gemini" or config.get("LLM_MODEL") != MODEL:
            raise ProviderError("gemini_model_not_configured")
        if config.get("LLM_BUDGET_USD") != "0" or config.get("GEMINI_FREE_TIER_ONLY") != "true":
            raise ProviderError("free_tier_project_unconfirmed")
        try:
            self.rpm = int(config.get("GEMINI_REQUESTS_PER_MINUTE") or MAX_RPM)
            self.rpd = int(config.get("GEMINI_REQUESTS_PER_DAY") or MAX_RPD)
            self.tpm = int(config.get("GEMINI_TOKENS_PER_MINUTE") or MAX_TPM)
        except ValueError:
            raise ProviderError("invalid_local_rate_limit") from None
        if 0 in (self.rpm, self.rpd, self.tpm):
            raise ProviderError("local_quota_zero")
        if min(self.rpm, self.rpd, self.tpm) < 1:
            raise ProviderError("invalid_local_rate_limit")
        if self.rpm > MAX_RPM or self.tpm > MAX_TPM or self.rpd > MAX_RPD:
            raise ProviderError("local_rate_limit_exceeds_safety_cap")
        self.run_id = run_id
        self.path = Path(quota_db)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock, self.sleep = clock, sleep
        self.opener = opener or build_opener(NoRedirect())
        with closing(self.connection()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS attempts (at REAL NOT NULL)")
            columns = {row[1] for row in db.execute("PRAGMA table_info(attempts)")}
            for name, kind in (("run_id", "TEXT"), ("reserved_tokens", "INTEGER"),
                               ("input_tokens", "INTEGER"), ("output_tokens", "INTEGER"),
                               ("total_tokens", "INTEGER"),
                               ("status", "TEXT")):
                if name not in columns:
                    db.execute(f"ALTER TABLE attempts ADD COLUMN {name} {kind}")
            db.execute("CREATE TABLE IF NOT EXISTS cooldown (id INTEGER PRIMARY KEY, until REAL)")
            db.execute("CREATE INDEX IF NOT EXISTS attempts_at ON attempts(at)")

    def connection(self):
        return sqlite3.connect(self.path, timeout=15)

    def reserve(self, tokens):
        if tokens > self.tpm:
            raise ProviderError("local_prompt_exceeds_tpm")
        while True:
            now = self.clock()
            with closing(self.connection()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                cooldown = db.execute("SELECT until FROM cooldown WHERE id=1").fetchone()
                if cooldown and cooldown[0] > now:
                    raise ProviderError("provider_quota_paused")
                day_start = datetime.fromtimestamp(now, PACIFIC).replace(
                    hour=0, minute=0, second=0, microsecond=0).timestamp()
                if db.execute("SELECT count(*) FROM attempts WHERE at >= ?", (day_start,)).fetchone()[0] >= self.rpd:
                    raise ProviderError("local_daily_quota")
                last = db.execute("SELECT max(at) FROM attempts").fetchone()[0]
                wait = 0 if last is None else max(0, last + 60 / self.rpm - now)
                recent = db.execute("SELECT at, coalesce(reserved_tokens, ?) FROM attempts "
                                    "WHERE at > ? ORDER BY at", (self.tpm, now - 60)).fetchall()
                remaining = sum(row[1] for row in recent)
                for at, reserved in recent:
                    if remaining + tokens <= self.tpm:
                        break
                    wait = max(wait, at + 60 - now)
                    remaining -= reserved
                if not wait:
                    return db.execute("INSERT INTO attempts(at,run_id,reserved_tokens,status) "
                                      "VALUES (?,?,?,?)", (now, self.run_id, tokens, "reserved")).lastrowid
            self.sleep(wait)

    def record(self, attempt_id, status, usage=None):
        if attempt_id is None:
            return
        usage = usage or {}
        with closing(self.connection()) as db, db:
            db.execute("UPDATE attempts SET status=?, input_tokens=?, output_tokens=?, total_tokens=? WHERE rowid=?",
                       (status, usage.get("promptTokenCount"), usage.get("candidatesTokenCount"), usage.get("totalTokenCount"),
                        attempt_id))

    def usage(self):
        with closing(self.connection()) as db:
            requests, responses, input_tokens, output_tokens, total_tokens, complete_usage = db.execute(
                "SELECT count(*), count(input_tokens), coalesce(sum(input_tokens),0), "
                "coalesce(sum(output_tokens),0), coalesce(sum(total_tokens),0), count(total_tokens) "
                "FROM attempts WHERE run_id=?", (self.run_id,)
            ).fetchone()
        return {"generation_requests": requests, "requests_with_token_usage": responses,
                "input_tokens": input_tokens, "output_tokens": output_tokens,
                "total_tokens": total_tokens if complete_usage else None,
                "requests_with_total_token_usage": complete_usage}

    def pause(self, seconds):
        with closing(self.connection()) as db, db:
            db.execute("INSERT INTO cooldown VALUES (1, ?) ON CONFLICT(id) DO UPDATE "
                       "SET until=max(until, excluded.until)", (self.clock() + seconds,))

    def request(self, endpoint, payload=None, *, max_attempts=3):
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if body is not None and len(body) > 20_000:
            raise ProviderError("prompt_size_limit")
        request = Request(f"{BASE}/models/{MODEL}{endpoint}", data=body, headers={
            "x-goog-api-key": self.key, "Content-Type": "application/json",
        })
        for attempt in range(max_attempts):
            # Reserve UTF-8 request bytes as a deliberately conservative input-token ceiling.
            attempt_id = self.reserve(len(body)) if body is not None else None
            try:
                with self.opener.open(request, timeout=30) as response:
                    result = json.loads(response.read(128 * 1024))
                    self.record(attempt_id, "ok", result.get("usageMetadata"))
                    return result
            except HTTPError as exc:
                if exc.code == 429:
                    limit = retry_seconds(exc.headers.get("Retry-After"), self.clock())
                    # Only inspect structured quota fields; do not retain provider error bodies.
                    detail = exc.read(64 * 1024)
                    zero = re.search(rb'"quotaValue"\s*:\s*"?0"?(?:[,}\s])', detail) is not None
                    self.pause(max(60, limit))
                    exc.close()
                    code = "provider_quota_paused_http_429_quota_zero" if zero else "provider_quota_paused_http_429"
                    self.record(attempt_id, code)
                    raise ProviderError(code) from None
                transient = exc.code in {500, 502, 503, 504}
                code = f"gemini_http_{exc.code}"
                exc.close()
            except (URLError, TimeoutError):
                transient, code = True, "gemini_transport_failure"
            except (UnicodeError, ValueError):
                self.record(attempt_id, "gemini_invalid_response_envelope")
                raise ProviderError("gemini_invalid_response_envelope") from None
            self.record(attempt_id, code)
            if not transient or attempt == max_attempts - 1:
                raise ProviderError(code) from None
            self.sleep(2 ** attempt)

    def available(self):
        info = self.request("")
        if "generateContent" not in info.get("supportedGenerationMethods", []):
            raise ProviderError("gemini_generation_unavailable")

    def generate(self, packages, *, seed=None, prompt=SYSTEM_PROMPT, max_attempts=3):
        started = self.clock()
        response = self.request(":generateContent", {
            "systemInstruction": {"parts": [{"text": prompt}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps({"candidates": packages})}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 1024,
                                 "responseMimeType": "application/json", "responseJsonSchema": SCHEMA,
                                 "thinkingConfig": {"thinkingLevel": "minimal"},
                                 **({"seed": seed} if seed is not None else {})},
        }, max_attempts=max_attempts)
        candidates = response.get("candidates") or [{}]
        parts = candidates[0].get("content", {}).get("parts", [])
        usage = response.get("usageMetadata", {})
        return Generation("".join(part.get("text", "") for part in parts if not part.get("thought")),
                          usage.get("promptTokenCount"), usage.get("candidatesTokenCount"),
                          round((self.clock() - started) * 1000), response.get("modelVersion"))


def retry_seconds(value, now):
    if not value:
        return 60
    try:
        return max(0, int(value))
    except ValueError:
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(0, int((date - datetime.fromtimestamp(now, timezone.utc)).total_seconds()))
        except (ValueError, TypeError, OverflowError):
            return 60
