"""One-time gate for a privately rotated TracePilot credential, before dev resumes."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time

from research.experiments import MODEL, encoded, source_digest, validate_response, write_json
from research.gemini import Gemini, ProviderError


def main():
    if not os.environ.get("LLM_API_KEY"):
        raise SystemExit("Set LLM_API_KEY in the process environment")
    data = Path("data")
    result = Path("results/rotation_smoke.json")
    client = Gemini(data / "gemini_quota.sqlite3", run_id="rotation-smoke")
    binding = hashlib.sha256(client.key.encode()).hexdigest()
    marker = data / "gemini_smoke.json"
    proof = json.loads(marker.read_text())
    with sqlite3.connect(data / "experiments/dev-gemini.sqlite3") as db:
        cfg = json.loads(db.execute("SELECT content FROM config").fetchone()[0])
        if cfg["source"] != source_digest(data) or cfg["model"] != MODEL or cfg["split"] != "dev":
            raise SystemExit("Checkpoint mismatch")
        if result.exists():
            if (json.loads(result.read_text())["schema_valid"] and
                    proof["key_binding"] == cfg["key_binding"] == binding):
                return
            raise SystemExit("Existing rotation attempt requires review")
        if proof["key_binding"] != cfg["key_binding"] or cfg["key_binding"] == binding:
            raise SystemExit("Awaiting private TracePilot credential rotation")
        if client.usage()["generation_requests"]:
            raise SystemExit("Prior rotation request requires review")
        started = time.monotonic()
        try:
            response = client.generate([{"service": "gateway", "evidence": [
                {"id": "E-gateway-1", "kind": "metric", "anomaly_score": 10}
            ]}], seed=42, max_attempts=1)
            valid = not validate_response(response.text, ["gateway"], {"gateway": {"E-gateway-1"}}).fallback
            status = "passed" if valid else "structured_smoke_invalid"
        except ProviderError as error:
            status, valid = error.code, False
        write_json(result, {"model": MODEL, "status": status,
                            "latency_ms": round((time.monotonic() - started) * 1000), "schema_valid": valid})
        if not valid:
            raise SystemExit(status)
        cfg["key_binding"] = binding
        db.execute("UPDATE config SET content=?", (encoded(cfg),))
        write_json(marker, {"model": MODEL, "key_binding": binding, "passed": True})


if __name__ == "__main__":
    main()
