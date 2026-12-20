import json
from pathlib import Path

from app.api.config import DEMO
from app.api.db import Case, Session


def seed():
    if not DEMO:
        return
    demos = json.loads(Path("app/demo/replays.json").read_text(encoding="utf-8"))
    with Session.begin() as db:
        for row in demos:
            if db.get(Case, row["id"]) is None:
                db.add(Case(**row))


if __name__ == "__main__":
    seed()
