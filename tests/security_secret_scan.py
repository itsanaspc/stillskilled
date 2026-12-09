"""Report credential indicators by scope and path. Secret values are never printed."""

import os
import re
import subprocess
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
KEYS = (
    "DJANGO_SECRET_KEY",
    "DB_PASSWORD",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "SMTP_PASSWORD",
)
PATTERNS = {
    "Google API key": re.compile(rb"\bAIza[A-Za-z0-9_-]{35}\b"),
    "Groq API key": re.compile(rb"\bgsk_[A-Za-z0-9]{40,}\b"),
    "private key": re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----"),
    "GitHub token": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{35,}|github_pat_[A-Za-z0-9_]{40,})\b"),
    "AWS access key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
}
PRIVATE_DIRS = {".qa", ".research-exports", "test-results", "playwright-report"}
PRIVATE_EXT = {".key", ".pem", ".pfx", ".sqlite", ".sqlite3", ".backup", ".dump"}


def git(*args, data=None):
    return subprocess.check_output(["git", *args], cwd=ROOT, input=data)


def private_path(name):
    path = Path(name)
    return bool(
        set(path.parts) & PRIVATE_DIRS
        or path.suffix in PRIVATE_EXT
        or (path.name.startswith(".env") and path.as_posix() != "backend/.env.example")
    )


def scan():
    candidates = {**dotenv_values(ROOT / "backend/.env", interpolate=False), **os.environ}
    known = {
        name: value.encode() for name in KEYS if (value := candidates.get(name)) and len(value) >= 8
    }
    paths = {
        name
        for name in git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
        .decode()
        .split("\0")
        if name
    }
    findings = set()

    def check(scope, path, data):
        if private_path(path):
            findings.add((scope, path, "private artifact path"))
        for name, pattern in PATTERNS.items():
            if pattern.search(data):
                findings.add((scope, path, name))
        for name, secret in known.items():
            if secret in data:
                findings.add((scope, path, f"configured {name}"))
        if path == "backend/.env.example":
            for name in KEYS:
                if re.search(rb"(?m)^" + name.encode() + rb"=[^\r\n]+", data):
                    findings.add((scope, path, f"nonempty example {name}"))

    for path in sorted(paths):
        file = ROOT / path
        if file.is_file():
            check("working tree", path, file.read_bytes())

    index = {}
    for row in git("ls-files", "-s", "-z").split(b"\0"):
        if row:
            meta, path = row.decode().split("\t", 1)
            index[meta.split()[1]] = path

    history = {}
    for line in git("rev-list", "--all", "--reflog", "--objects").decode().splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2:
            history[parts[0]] = parts[1]

    for scope, objects in (("index", index), ("reachable history and reflogs", history)):
        requested = ("\n".join(objects) + "\n").encode()
        wire = git("cat-file", "--batch", data=requested)
        offset = 0
        count = 0
        for identity, path in objects.items():
            end = wire.index(b"\n", offset)
            sha, kind, size = wire[offset:end].split()
            if sha.decode() != identity:
                raise RuntimeError("Unexpected Git object response")
            offset = end + 1
            length = int(size)
            if kind == b"blob":
                check(scope, path, wire[offset : offset + length])
                count += 1
            offset += length + 1
        print(f"{scope}: {count} blobs checked")

    bundle = [
        path
        for name in ("dist", "dist-release")
        for path in (ROOT / name).rglob("*")
        if path.is_file()
    ]
    for path in bundle:
        check("production bundle", path.relative_to(ROOT).as_posix(), path.read_bytes())
    print(
        f"Working tree: {len(paths)} paths checked; production bundle: {len(bundle)} files checked."
    )
    for scope, path, category in sorted(findings):
        print(f"{scope}: {path}: {category}")
    print(f"{len(findings)} credential or artifact indicators.")
    return bool(findings)


if __name__ == "__main__":
    raise SystemExit(scan())
