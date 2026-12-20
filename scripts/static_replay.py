"""Build a standalone replay page with no runtime API or raw log templates."""
import json
from pathlib import Path

rows = json.loads(Path("app/demo/replays.json").read_text(encoding="utf-8"))
public = []
for row in rows:
    payload = {k: row["payload"][k] for k in ("candidates", "ordering", "timeline", "packages")}
    for package in payload["packages"]:
        for evidence in package["evidence"]:
            evidence.pop("error_templates", None)
    public.append({"name": row["name"], "payload": payload})
page = Path("replay/index.html").read_text(encoding="utf-8")
target = Path("dist/tracepilot-replay")
target.mkdir(exist_ok=True, parents=True)
(target / "index.html").write_text(
    page.replace("/*REPLAYS*/[]", json.dumps(public).replace("<", r"\u003c")), encoding="utf-8")
