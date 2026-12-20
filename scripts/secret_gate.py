"""Check tracked text for private credential material without echoing matches."""

from pathlib import Path
import re
import subprocess

PATTERNS = (
    re.compile(rb"AIza[A-Za-z0-9_-]{35}"),
    re.compile(rb"AQ\.[A-Za-z0-9_-]{25,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"(?m)^LLM_API_KEY[ \t]*=[ \t]*[^\s#][^\r\n]*$"),
)


def main():
    paths = subprocess.check_output(["git", "ls-files", "-z"]).split(b"\0")
    failed = []
    for raw in filter(None, paths):
        path = Path(raw.decode("utf-8"))
        if not path.is_file():
            continue
        content = path.read_bytes()
        if b"\0" not in content[:4096] and any(pattern.search(content) for pattern in PATTERNS):
            failed.append(str(path))
    if failed:
        raise SystemExit(f"Potential credential in tracked files: {', '.join(failed)}")
    print("Tracked-file credential scan passed.")


if __name__ == "__main__":
    main()
