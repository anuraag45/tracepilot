"""Install the pinned custom causal-learn modules required by upstream RCD."""

import sys
import sysconfig
from pathlib import Path
from urllib.request import urlopen

REVISION = "3c3e25f3f50a511beb777117b63ead4acb8fdf5a"
MODULES = (
    "search/ConstraintBased/FCI.py",
    "utils/Fas.py",
    "utils/PCUtils/SkeletonDiscovery.py",
    "graph/GraphClass.py",
)


def main():
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Install RCD overrides inside its virtual environment.")
    package = Path(sysconfig.get_path("purelib")) / "causallearn"
    for module in MODULES:
        path = package / module
        if not path.is_file():
            raise SystemExit("Install the pinned causal-learn package first.")
        url = f"https://raw.githubusercontent.com/phamquiluan/RCAEval/{REVISION}/lib/causallearn/{module}"
        with urlopen(url, timeout=30) as response:
            content = response.read()
        compile(content, path.name, "exec")
        temporary = path.with_suffix(".py.tracepilot-tmp")
        temporary.write_bytes(content)
        temporary.replace(path)


if __name__ == "__main__":
    main()
