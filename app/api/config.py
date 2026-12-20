import os
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///tracepilot-local.sqlite3")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
STORAGE = Path(os.environ.get("TRACEPILOT_STORAGE", "data/app"))
ORIGIN = os.environ.get("TRACEPILOT_ORIGIN", "http://localhost:3000")
DEMO = os.environ.get("TRACEPILOT_DEMO", "true") == "true"
MAX_UPLOAD = int(os.environ.get("TRACEPILOT_UPLOAD_MB", "25")) * 1024 * 1024
QUEUE = "tracepilot"
