import ipaddress
import os
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///tracepilot-local.sqlite3")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
STORAGE = Path(os.environ.get("TRACEPILOT_STORAGE", "data/app"))
ORIGIN = os.environ.get("TRACEPILOT_ORIGIN", "http://localhost:3000")
DEMO = os.environ.get("TRACEPILOT_DEMO", "true") == "true"


def upload_limit(value):
    try:
        megabytes = int(value)
    except ValueError:
        megabytes = 0
    if not 1 <= megabytes <= 1024:
        raise RuntimeError("TRACEPILOT_UPLOAD_MB must be a whole number from 1 to 1024")
    return megabytes * 1024 * 1024


MAX_UPLOAD = upload_limit(os.environ.get("TRACEPILOT_UPLOAD_MB", "25"))
def trusted_proxies(value):
    networks = []
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            raise RuntimeError("TRACEPILOT_TRUSTED_PROXY_CIDRS must be comma separated CIDR ranges") from None
    return tuple(networks)


TRUSTED_PROXY_CIDRS = trusted_proxies(os.environ.get("TRACEPILOT_TRUSTED_PROXY_CIDRS", ""))
QUEUE = "tracepilot"
